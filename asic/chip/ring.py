"""焊盘环：从引脚表 computer/pins.csv 生成顶层 chip_top.sv、摆放次序和一张焊盘清单。只用标准库。

    python3 ring.py                 重新生成 gen/ 里的三个文件
    python3 ring.py --check         不写文件，只看 gen/ 是不是最新的（引脚表改了却忘了重做，就在这里报错）
    python3 ring.py --show          打印一圈焊盘，照芯片正面看过去的样子
    python3 ring.py --size 1760     这么大的芯片放得下吗，焊盘之间空多少

板子、封装、芯片用的是同一张引脚表，所以谁也不用再抄一遍：
    gen/chip_top.sv     顶层：每个引脚例化一个 IO 单元，里面再例化 chip_core（模块叫别的名字时，用 -DCORE=名字）。端口名就是引脚表里的网络名
    gen/ring.yaml       每条边上从左到右、从下到上依次是哪些 IO 单元，LibreLane 照着摆
    gen/ring.csv        焊盘清单：第几个、哪条边、哪个引脚、用哪种单元。地焊盘打线到底下的大焊盘，引脚号写 49

QFN 的引脚从左上角开始，逆时针数：左边从上往下 1 – 12，下边从左往右 13 – 24，右边从下往上 25 – 36，上边从右往左 37 – 48。
芯片正面朝上粘在中间，焊盘照同样的次序排，焊线就不会交叉。

chip_core 的端口名字按方向来（x 是网络名的小写）：
    in   x_i                 引脚上的值
    out  x_o                 要送出去的值（连着 flash 的三根另有 x_oe，见 RELEASE）
    io   x_i  x_o  x_oe      oe 是 1 才往外送
    od   x_oe（ps2 另有 x_i） 开漏：oe 是 1 就拉低，是 0 就松手，靠板子上的电阻拉高
"""
from __future__ import annotations

import csv
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PINS = ROOT / "computer" / "pins.csv"
GEN = HERE / "gen"

# IO 单元的名字里有 4、16、30 mA。那是输出对着另一根电源短路时的电流，不是能稳稳带动的电流；最慢的工艺角里只剩 2.3、9.3、17.4 mA。
# 25 MHz 的 QSPI 线带着两颗芯片和一段走线，VGA 要推电阻网络，都用最大的
DRIVE = {"qspi": 30, "sd": 30, "vga": 30, "led": 30}
OTHER = 16
# 输出里有三根也要能放手：按住复位键的时候，芯片放开 flash 的每一根线，板子上的编程器才能去写它。FPGA 在配置之前也是这样
RELEASE = {"QSPI_SCK", "FLASH_CS_N", "PSRAM_CS_N"}
# 哪一种电源引脚接哪一种电源单元。29 号脚（+1V2_PLL）在板子上隔着 100 Ω，那是给 FPGA 的锁相环滤波用的：焊盘照样有，
# 可是送不进多少电流，算内核供电的时候不数它，只数 5 号和 30 号
SUPPLY = {"+3V3": "IOVDD", "+1V2": "VDD", "+1V2_PLL": "VDD"}
EMPTY = {"VPP_2V5"}                                     # 只有 FPGA 要的引脚（24 号）：芯片上没有这个焊盘
# 封装的 48 个引脚里没有地：地从芯片上直接打线到底下的大焊盘。所以环里要另加地焊盘，写在“哪个引脚后面”。
# IOVSS 给输出级和防静电用，每个 3.3 V 电源旁边一个，输出多的两边再各加一个；VSS 给内核，挨着 1.2 V
GROUND = {1: "IOVSS", 5: "VSS", 16: "IOVSS", 22: "IOVSS", 24: "VSS", 30: "VSS", 33: "IOVSS", 40: "IOVSS", 45: "VSS"}

SIDES = ("WEST", "SOUTH", "EAST", "NORTH")             # 逆时针，从左上角的 1 号引脚开始
PAD_W, CORNER, EDGE = 80, 180, 140                      # IO 单元宽，角单元边长，单元外沿到芯片边的距离（放打线焊盘和封口环）


@dataclass
class Pad:
    pin: int | None          # 封装引脚号；地焊盘没有
    net: str                 # 端口名，电源就是 IOVDD / IOVSS / VDD / VSS
    kind: str                # in out io od power
    cell: str                # IO 单元，去掉前缀 sg13g2_IOPad
    side: str
    group: str = ""
    what: str = ""
    board: str = ""          # 板子上叫什么：信号同名，电源是 +3V3、+1V2，地都是 GND

    @property
    def sig(self) -> str:
        return self.net.lower()

    @property
    def inst(self) -> str:                               # 名字里带引脚号，在版图和报告里一眼认得出
        return f"p{self.pin:02d}_{self.sig}" if self.pin else f"g{self.after:02d}_{self.sig}"

    after: int = 0           # 地焊盘：排在几号引脚后面


def read_pins(path: Path = PINS) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return [r for r in rows if int(r["pin"]) <= 48]      # 49 是底下的大焊盘


def pad_of(r: dict) -> Pad | None:
    pin, net, kind, group = int(r["pin"]), r["net"], r["dir"], r["group"]
    side = SIDES[(pin - 1) // 12]
    if r["ice40"] in EMPTY:
        return None
    if kind == "power":
        s = SUPPLY[net]
        return Pad(pin, s, "power", {"IOVDD": "IOVdd", "VDD": "Vdd"}[s], side, group, r["what"], net)
    ma = DRIVE.get(group, OTHER)
    cell = {"in": "In", "out": f"TriOut{ma}mA" if net in RELEASE else f"Out{ma}mA", "io": f"InOut{ma}mA",
            "od": f"InOut{ma}mA" if group == "ps2" else f"TriOut{ma}mA"}[kind]       # 只往外拉低、从来不读的，用没有输入级的
    return Pad(pin, net, kind, cell, side, group, r["what"], net)


def ring() -> list[Pad]:
    """逆时针一圈，从 1 号引脚开始。"""
    out: list[Pad] = []
    for r in read_pins():
        p, pin = pad_of(r), int(r["pin"])
        if p:
            out.append(p)
        if pin in GROUND:
            g = GROUND[pin]
            out.append(Pad(None, g, "power", {"IOVSS": "IOVss", "VSS": "Vss"}[g], SIDES[(pin - 1) // 12], "power", "打线到底下的大焊盘", "GND", after=pin))
    return out


def by_side(pads: list[Pad]) -> dict[str, list[Pad]]:
    """LibreLane 要的次序：上下两边从左到右，左右两边从下到上。"""
    s = {k: [p for p in pads if p.side == k] for k in SIDES}
    return {"SOUTH": s["SOUTH"], "EAST": s["EAST"], "NORTH": s["NORTH"][::-1], "WEST": s["WEST"][::-1]}


# ───────────────────────────────── 写文件 ─────────────────────────────────
def ports(p: Pad) -> list[tuple[str, str, str]]:
    """chip_core 上的端口：（方向，名字，接 IO 单元的哪个脚）"""
    x = p.sig
    if p.kind == "in":
        return [("input ", f"{x}_i", "p2c")]
    if p.kind == "out":
        return [("output", f"{x}_o", "c2p")] + ([("output", f"{x}_oe", "c2p_en")] if p.net in RELEASE else [])
    if p.kind == "io":
        return [("input ", f"{x}_i", "p2c"), ("output", f"{x}_o", "c2p"), ("output", f"{x}_oe", "c2p_en")]
    if p.kind == "od":
        return ([("input ", f"{x}_i", "p2c")] if p.cell.startswith("InOut") else []) + [("output", f"{x}_oe", "c2p_en")]
    return []


def top_sv(pads: list[Pad]) -> str:
    sig = [p for p in pads if p.kind != "power"]
    o = ["// 芯片的顶层：一圈 IO 单元，中间是真正的电路。由 ring.py 照 computer/pins.csv 生成，不要手改。",
         "// 每个 IO 单元都有四根电源：iovdd / iovss 是 3.3 V 那一边，vdd / vss 是 1.2 V 的内核。相邻的单元靠在一起，环就接通了。",
         "`default_nettype none", "",
         "`ifdef USE_POWER_PINS", "    `define PG .iovdd(IOVDD), .iovss(IOVSS), .vdd(VDD), .vss(VSS)", "    `define PGC `PG,",
         "`else", "    `define PG", "    `define PGC", "`endif", "`ifndef CORE", "    `define CORE chip_core", "`endif", "", "module chip_top (", "`ifdef USE_POWER_PINS",
         "    inout wire IOVDD, inout wire IOVSS, inout wire VDD, inout wire VSS,", "`endif"]
    w = max(len(p.net) for p in sig)
    o += [f"    inout wire {p.net}{',' if p is not sig[-1] else ' '}{' ' * (w - len(p.net))}   // {p.pin:>2}  {p.what}" for p in sig]
    o += [");"]
    nets = [n for p in sig for _, n, _ in ports(p)]
    o += ["    logic " + ", ".join(nets[i:i + 8]) + ";" for i in range(0, len(nets), 8)]
    for side in SIDES:
        o += ["", f"    // {dict(WEST='左边，从上往下', SOUTH='下边，从左往右', EAST='右边，从下往上', NORTH='上边，从右往左')[side]}"]
        for p in (q for q in pads if q.side == side):
            cell = f"sg13g2_IOPad{p.cell}"
            if p.kind == "power":
                o.append(f"    (* keep *) {cell:<24} {p.inst} (`PG);")
                continue
            conn = [f".{pin}({n})" for _, n, pin in ports(p)]
            if p.kind == "od":
                conn.append(".c2p(1'b0)")                 # 开漏：要送的永远是 0，只决定送还是不送
            o.append(f"    {cell:<24} {p.inst} (`PGC .pad({p.net}), {', '.join(conn)});")
    o += ["", "    (* keep *) `CORE u_core ("]
    o += ["        " + ", ".join(f".{n}" for n in nets[i:i + 6]) + ("," if i + 6 < len(nets) else "") for i in range(0, len(nets), 6)]
    o += ["    );", "endmodule", "", "`undef PG", "`undef PGC", "`default_nettype wire", ""]
    return "\n".join(o)


def ring_yaml(pads: list[Pad]) -> str:
    o = ["# 每条边上的 IO 单元，按 LibreLane 要的次序：上下两边从左到右，左右两边从下到上。由 ring.py 生成，不要手改。"]
    for side, ps in by_side(pads).items():
        o += [f"PAD_{side}:"] + [f"  - {p.inst}" for p in ps]
    return "\n".join(o) + "\n"


def ring_csv(pads: list[Pad]) -> str:
    o = ["n,side,pin,net,board,kind,cell,inst,what"]
    o += [f"{k},{p.side.lower()},{p.pin or 49},{p.net},{p.board},{p.kind},sg13g2_IOPad{p.cell},{p.inst},{p.what}" for k, p in enumerate(pads, 1)]
    return "\n".join(o) + "\n"


FILES = {"chip_top.sv": top_sv, "ring.yaml": ring_yaml, "ring.csv": ring_csv}


# ───────────────────────────────── 尺寸 ─────────────────────────────────
def gaps(n: int, size: float) -> tuple[float, float]:
    """和 LibreLane 的 pad_cfg.tcl 同一个算法：（焊盘之间空多少，两头到角单元空多少），单位 µm。放不下就是负数。"""
    room = size - 2 * EDGE - 2 * CORNER - n * PAD_W
    if room < 0:
        return room, room
    between = room // (n + 1)
    return between, (room - between * (n - 1)) / 2


def fits(pads: list[Pad], w: float, h: float) -> list[str]:
    """放不下，或者两头的空隙不是整数微米（填充单元最窄 1 µm），就说出来。"""
    bad = []
    for side, ps in by_side(pads).items():
        size = w if side in ("SOUTH", "NORTH") else h
        b, e = gaps(len(ps), size)
        if b < 0:
            bad.append(f"{side}：{len(ps)} 个焊盘要 {len(ps) * PAD_W + 2 * EDGE + 2 * CORNER} µm，只有 {size:g}")
        elif e != int(e):
            bad.append(f"{side}：{size:g} µm 时两头各空 {e} µm，不是整数，填不满")
    return bad


def show(pads: list[Pad]) -> None:
    s = {k: [p for p in pads if p.side == k] for k in SIDES}
    lab = lambda p: f"{p.pin or '·'} {p.net}"
    n = max(len(v) for v in s.values())
    print("上边，从左到右：" + "  ".join(lab(p) for p in s["NORTH"][::-1]))
    print("下边，从左到右：" + "  ".join(lab(p) for p in s["SOUTH"]))
    west, east = s["WEST"], s["EAST"][::-1]
    print(f"\n{'左边（从上到下）':<22}{'右边（从上到下）'}")
    for i in range(n):
        a = lab(west[i]) if i < len(west) else ""
        b = lab(east[i]) if i < len(east) else ""
        print(f"  {a:<26}{b}")
    count: dict[str, int] = {}
    for p in pads:
        count[p.cell] = count.get(p.cell, 0) + 1
    print(f"\n一共 {len(pads)} 个：" + "，".join(f"{k} × {v}" for k, v in sorted(count.items(), key=lambda kv: -kv[1])))
    print("每边 " + " / ".join(str(len(s[k])) for k in SIDES) + f" 个，最小的芯片边长 {n * PAD_W + 2 * EDGE + 2 * CORNER} µm")


def main(argv: list[str]) -> int:
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    pads = ring()
    if "--show" in argv:
        show(pads)
        return 0
    if "--size" in argv:
        size = float(argv[argv.index("--size") + 1])
        bad = fits(pads, size, size)
        for side, ps in by_side(pads).items():
            b, e = gaps(len(ps), size)
            print(f"{side:<6} {len(ps)} 个，中心距 {PAD_W + b:g} µm，两头各空 {e:g} µm")
        print("FAIL  " + "；".join(bad) if bad else f"PASS  {size:g} × {size:g} µm 放得下")
        return 1 if bad else 0
    old = [n for n, f in FILES.items() if not (GEN / n).exists() or (GEN / n).read_text(encoding="utf-8") != f(pads)]
    if "--check" in argv:
        print("FAIL  gen/ 不是最新的，先运行 make ring：" + "、".join(old) if old else "PASS  gen/ 和引脚表一致")
        return 1 if old else 0
    GEN.mkdir(exist_ok=True)
    for n, f in FILES.items():
        (GEN / n).write_text(f(pads), encoding="utf-8")
    print("写好了 " + "、".join(f"gen/{n}" for n in FILES) + f"：{len(pads)} 个焊盘" + ("" if old else "（和原来一样）"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
