"""检查单：把数据手册对电路板的要求写成程序，拿网表来对。

    python3 rules.py                     检查 G1 的整块板
    python3 rules.py --only U1           桌上只有一颗芯片
    python3 rules.py --without C6 R18    这几个器件没有焊
    python3 rules.py --swap U2.2 U2.5    这两只引脚的线接反了        --cut U1.30   这只脚没有接上
    python3 rules.py --edit R50=10k      换一个值                    --edit R7.1=+5V   这只脚改接到别的网络
    python3 rules.py --grow              照 data/steps.txt 一步一步搭起来，看单子怎样变短
    python3 rules.py --net 文件          换一份网表：.net，或者每行一个器件的纯文字
每条规矩后面是出处，页码是 PDF 文件的第几页；简称的全名在 data/SOURCE.txt。
"""
import argparse
import json
import re
import sys

from net import G1, HERE, load
from show import rows

# iCE40UP5K-SG48 的引脚。中间的是信号，两头的是电源
CORE, PLL, VCCIO, SPI_VCC, VPP, PAD = ("U1.5", "U1.30"), "U1.29", ("U1.1", "U1.33"), "U1.22", "U1.24", "U1.49"
DONE, RESET, SO, SCK, SS, SI = "U1.7", "U1.8", "U1.14", "U1.15", "U1.16", "U1.17"
CLOCKS = ("U1.20", "U1.35", "U1.37", "U1.44")                       # 能直接上全局时钟网络的四只脚
POWER = (*CORE, PLL, *VCCIO, SPI_VCC, VPP, PAD)

# 会往外送电的器件：输入、使能、输出各是几号脚，送出几伏（None：进来几伏就是几伏）
SUPPLY = {"TLV757": ("1", "3", "5", 1.2), "TLV755": ("6", "4", "1", 3.3), "TPS22917": ("1", "3", "6", None)}
VDD = {"W25Q": "8", "APS6404": "8", "APX803S": "3", "SN74LVC125": "14", "25MHz": "4", "microSD": "4"}      # 别的器件，电源是几号脚
RAMP = 0.30                 # TLV755P、TLV757P：输出从 0 升到 94 %，不管几伏都是 0.30 ms（从两份手册的曲线上量的）
HOLD = {0.35: 0.30, 0.50: 0.44, 0.75: 0.67, 1.10: 0.92}                   # 自恢复保险丝：标的是 23 °C 的数，40 °C 时一直通过这么多才不断开（MF-NSMF 手册第 2 页）
RULES = []
# 查过、知道、G1 没有做到的。单子空了，不等于什么都做到了；check.py 会核对这三条是不是还没有做到
UNMET = (("和电脑谈妥以前，只拿 100 mA", "USB 2.0 §7.2.1", "一插上就要 210 mA 左右"),
         ("插上那一下多拿的电，不超过一只 10 µF 的电容", "USB 2.0 §7.2.4.1", "make startup 的最后一行"),
         ("PSRAM 上电的头 150 µs，时钟和四根数据线都是低的", "APS6404L 8", "SCK 照 FPGA 的检查表上拉了，IO2、IO3 也是"))


def rule(text, source):
    """登记一条规矩。函数逐条交出不满足的地方；一条也没有，就是满足。"""
    def keep(f):
        RULES.append((f.__name__, text, source, f))
        return f
    return keep


def find(b, *names):
    """按型号找器件。"""
    return next((p for p in b.parts.values() if p.value.startswith(names)), None)


def driver(b, net):
    """谁往这根线上送电：(器件, 输入脚的网络, 使能脚的网络, 额定电压)。"""
    for p, n in b.on(net, "U"):
        for name, (vin, on, out, v) in SUPPLY.items():
            if p.value.startswith(name) and n == out:
                return p, p.pins.get(vin, ""), p.pins.get(on, ""), v
    return None


def volt(b, net, seen=()):
    """这根线上有几伏：顺着往回找，一直找到 USB 插座。没有人送电，就是 0。"""
    if not net or net in seen or net == "GND":
        return 0.0
    if any(p.value == "USB-C" and n in ("A4", "B4", "A9", "B9") for p, n in b.on(net, "J")):
        return 5.0
    d = driver(b, net)
    if d:
        p, vin, on, v = d
        up = volt(b, vin, (*seen, net))
        ready = on == vin or volt(b, on, (*seen, net)) > 1.0                # 使能脚要高过 1 V 才接通
        return (min(up, v) if v else up) if ready else 0.0
    for p, _ in b.on(net):                                                  # 保险丝、磁珠、小电阻：电过得去
        if p.kind in ("F", "FB") or (p.kind == "R" and p.size <= 100):
            other = (p.ends() - {net} or {""}).pop()
            if volt(b, other, (*seen, net)):
                return volt(b, other, (*seen, net))
    return 0.0


def slope(b, net):
    """这一路电源每毫秒升几伏。"""
    d = driver(b, net)
    if d is None:
        return None
    p, _, _, v = d
    if v:
        return 0.94 * v / RAMP
    ct = b.on(p.pins["4"], "C") if p.pins.get("4") else []                  # 开关 TPS22917：1900 / CT，CT 的单位是 pF
    return 1900 / (ct[0][0].size * 1e12) if ct else 44.0


def line(b, pin):
    """从这只脚出去的那根线，网络名的单子。中间串着不到 100 Ω 的电阻也算同一根：它只管波形，不管通断。"""
    net = b.net(pin)
    far = {(p.ends() - {net} or {""}).pop() for p, _ in b.on(net, "R") if p.size < 100}
    return sorted(n for n in {net, *far} if n and n != "GND" and not volt(b, n))


def pull_up(b, pin, lo=1e3, hi=12e3):
    """从这根线到 3.3 V 的上拉电阻。"""
    for net in line(b, pin):
        for p, _ in b.on(net, "R"):
            other = (p.ends() - {net} or {""}).pop()
            if 3.0 < volt(b, other) < 3.6 and lo <= p.size <= hi:
                return p
    return None


# ──────────────── 电源 ────────────────
@rule("每只电源脚都接上，电压也对", "手册 29、30、42")
def power(b):
    for pins, lo, hi in (((*CORE, PLL), 1.14, 1.26), ((*VCCIO, SPI_VCC), 3.14, 3.46), ((VPP,), 2.30, 3.46)):
        wrong = {}                                                          # 几伏 -> 哪几只脚，毛病相同的写在一行
        for pin in pins:
            v = volt(b, b.net(pin))
            if not lo <= v <= hi:
                wrong.setdefault(v, []).append(pin)
        for v, group in wrong.items():
            yield f"{'、'.join(group)} 要 {lo:.2f} – {hi:.2f} V，现在" + (f"是 {v:.1f} V" if v else "没有电")
    if b.net(PAD) != "GND":
        yield "底下的大焊盘（U1.49）没有接地，它是这颗芯片唯一的地"


@rule("每只电源脚一只 100 nF，每种电压再加 4.7 µF", "检查表 8")
def caps(b):
    groups = {}
    for pin in (*CORE, *VCCIO, SPI_VCC, VPP):
        groups.setdefault(b.net(pin), []).append(pin)
    for net, pins in groups.items():
        # 网表不知道哪只电容放在哪只脚旁边，只能数总数，所以同一路上别的芯片也要算进来
        pins += [p.ref for p, n in b.on(net) for name, pin in VDD.items() if p.value.startswith(name) and n == pin]
        have = [c.size for c in b.between("C", net, "GND")]
        small, big = sum(90e-9 <= c < 4e-6 for c in have), sum(c >= 4.7e-6 for c in have)
        name = net or "电源脚"
        if small < len(pins):
            yield f"{name}：{len(pins)} 只电源脚在上面，100 nF 只有 {small} 只"
        if not big:
            yield f"{name}：没有 4.7 µF"


@rule("锁相环的电源先过 100 Ω，再加 4.7 µF 和 100 nF", "检查表 8、9")
def pll(b):
    net = b.net(PLL)
    if not any(p.size == 100 for p in b.between("R", net, b.net(CORE[0]))):
        yield "从 1.2 V 过来没有经过 100 Ω；不用锁相环也要有"
    have = [c.size for c in b.between("C", net, "GND")]
    if not (any(c >= 4.7e-6 for c in have) and any(90e-9 <= c < 4e-6 for c in have)):
        yield "缺 4.7 µF 或者 100 nF"


@rule("先有 1.2 V，后有 3.3 V", "检查表 10")
def order(b):
    for net in sorted({b.net(SPI_VCC), b.net(VPP)} - {""}):
        d = driver(b, net)
        if d and d[2] != b.net(CORE[0]):
            yield f"{net} 由 {d[0].ref} 送出，使能脚" + (f"接在 {d[2]} 上，不等 1.2 V" if d[2] else "空着")


@rule("每毫秒升 0.6 – 10 V，不能快，也不能慢", "手册 30")
def ramp(b):
    for net in sorted({b.net(CORE[0]), b.net(SPI_VCC), b.net(VPP)} - {""}):
        s = slope(b, net)
        if s and not 0.6 <= s <= 10:
            yield f"{net} 每毫秒升 {s:.2g} V"


@rule("稳压器的进出两边各有 1 µF", "TLV755P 3")
def ldo(b):
    for p in b.parts.values():
        for name, (vin, _, out, v) in SUPPLY.items():
            if v and p.value.startswith(name):
                for side, n in (("输入", vin), ("输出", out)):
                    if sum(c.size for c in b.between("C", p.pins.get(n, ""), "GND")) < 1e-6:
                        yield f"{p.ref} 的{side}一侧不到 1 µF，它可能会振荡"


# ──────────────── 复位、启动 ────────────────
@rule("复位线有上拉电阻，芯片里面没有", "手册 40")
def reset_up(b):
    if not pull_up(b, RESET):
        yield "CRESET_B（U1.8）没有上拉到 3.3 V"


@rule("电源都稳了以后，还有人把复位按住一会儿", "手册 30")
def reset_low(b):
    for p, n in b.on(b.net(RESET), "U"):
        if p.value.startswith("APX803S"):
            low, gnd = ("2", "1") if p.value.endswith("SA") else ("1", "2")         # SA、SR 两种，1 和 2 号脚正好相反
            if n == low and p.pins.get(gnd) == "GND" and p.pins.get("3") == b.net(SPI_VCC):
                return
    yield "只靠上拉不算复位电路：没有复位芯片盯着 3.3 V"


@rule("DONE 的上拉跟得上配置时钟", "检查表 11")
def done_up(b):
    gates = sum(n == "1" for _, n in b.on(b.net(DONE), "Q"))
    c = 10e-12 + 50e-12 * gates                 # 走线估 10 pF，栅极每只 50 pF
    top = 1 / (2 * 17e6 * c)                    # 配置时钟最快 17 MHz
    r = pull_up(b, DONE, 100)
    if r is None:
        yield "CDONE（U1.7）没有上拉到 3.3 V"
    elif r.size > top:
        yield f"{r.ref} 是 {r.value}，公式说最多 {top / 1000:.1f} kΩ"


@rule("SCK 上拉到 flash 的电源", "检查表 11")
def sck_up(b):
    if not pull_up(b, SCK):
        yield "SPI_SCK（U1.15）没有上拉"


@rule("flash 的片选有上拉，不然芯片会等别人来配置它", "检查表 11")
def ss_up(b):
    if not pull_up(b, SS):
        yield "SPI_SS_B（U1.16）没有上拉"


@rule("flash 的四根线、电源、地都接对", "W25Q128JV 6、61")
def flash(b):
    f = find(b, "W25Q")
    if f is None:
        yield "没有 flash，芯片没有地方取位流"
        return
    for mine, pin, name in ((SS, "1", "片选"), (SI, "2", "DO，数据出来"), (SO, "5", "DI，数据进去"), (SCK, "6", "时钟")):
        if f.pins.get(pin) not in line(b, mine):
            yield f"{f.ref}.{pin}（{name}）应当接 {mine}"
    if not 2.7 <= volt(b, f.pins.get("8", "")) <= 3.6 or f.pins.get("4") != "GND":
        yield f"{f.ref} 的电源或者地没有接"


@rule("flash 的 IO2、IO3 有上拉，没有人推的时候不悬着", "W25Q128JV 10、17")
def hold(b):
    # 型号末尾是 IM 的，这两只脚还是“写保护”和“暂停”，悬着可能停住；G1 用的 IQ，出厂就关掉了这个功能
    f = find(b, "W25Q")
    for pin, name in (("3", "WP"), ("7", "HOLD")) if f else ():
        if not pull_up(b, f"{f.ref}.{pin}"):
            yield f"{f.ref}.{pin}（{name}）没有上拉"


@rule("PSRAM 上电的时候片选是高的", "APS6404L 8")
def psram_ce(b):
    p = find(b, "APS6404", "LY68", "ESP-PSRAM")
    if p and not pull_up(b, f"{p.ref}.1"):
        yield f"{p.ref} 的片选没有上拉"


@rule("PSRAM 的电源上有 1 µF", "APS6404L 21")
def psram_cap(b):
    p = find(b, "APS6404", "LY68", "ESP-PSRAM")
    if p and not any(0.9e-6 <= c.size < 4e-6 for c in b.between("C", p.pins["8"], "GND")):
        yield f"{p.ref} 旁边没有 1 µF，只有别人的"


@rule("时钟从能上全局网络的脚进来", "手册 13、41")
def clock(b):
    osc = next((p for p in b.parts.values() if p.kind == "Y" and p.value.startswith("25M")), None)
    if osc is None:
        yield "没有 25 MHz 的时钟"
        return
    reach = {osc.pins["3"]} | {n for r, _ in b.on(osc.pins["3"], "R") if r.size <= 100 for n in r.ends()}
    if not reach & {b.net(p) for p in CLOCKS} - {""}:
        yield f"{osc.ref} 的输出没有接到 U1 的 20、35、37、44 号脚"
    if not 3.1 <= volt(b, osc.pins["4"]) <= 3.5 or osc.pins["1"] == "GND":
        yield f"{osc.ref} 没有电，或者被关掉了"


# ──────────────── 和外面打交道 ────────────────
@rule("USB-C 的两只 CC 脚各有自己的 5.1 kΩ", "AN5225 10、19")
def cc(b):
    j = next((p for p in b.parts.values() if p.value == "USB-C"), None)
    nets = [j.pins["A5"], j.pins["B5"]] if j else []
    if nets and nets[0] == nets[1]:
        yield "CC1 和 CC2 连在了一起"
    for name, net in zip(("CC1", "CC2"), nets):
        if not any(4590 <= p.size <= 5610 for p in b.between("R", net, "GND")):
            yield f"{name} 没有 5.1 kΩ 到地：插头这样插的时候，对方不给电"


def on_5v(b):
    """直接接在 USB 的 5 V 上的电容，加起来多少法拉。"""
    return sum(c.size for net in b.nets if volt(b, net) == 5.0 for c in b.between("C", net, "GND"))


@rule("直接接在 USB 5 V 上的电容不超过 10 µF", "USB 2.0 §7.2.4.1")
def vbus(b):
    if on_5v(b) > 10e-6:
        yield f"加起来 {on_5v(b) * 1e6:.1f} µF：插上的一瞬间，会把电脑那边的 5 V 拉下来"


@rule("保险丝在 40 °C 的屋子里，通得过全部同时最大的电流", "MF-NSMF 2")
def fuse(b):
    need = sum(r["max"] for r in rows("loads.csv")) / 1000
    for p in b.parts.values():
        if p.kind == "F" and HOLD.get(p.size, 0) < need:
            yield f"{p.ref} 标着 {p.value}，那是 23 °C 的数；40 °C 只剩 {HOLD.get(p.size, 0):.2f} A，板子最多要 {need:.2f} A"


@rule("USB 桥不直接推 flash 的线：中间的缓冲器只在复位时接通", "FT2232H 36")
def quiet(b):
    for name, pin in (("SCK", SCK), ("IO0", SO), ("IO1", SI), ("片选", SS)):
        for p, n in [end for net in line(b, pin) for end in b.on(net, "U")]:
            if p.value.startswith("FT2232"):
                yield f"{p.ref}.{n} 直接接在 {name} 上：不烧写的时候它一直推着高电平"
            enable = {"3": "1", "6": "4", "8": "10", "11": "13"}.get(n) if "74LVC125" in p.value else None
            if enable and p.pins[enable] != b.net(RESET):
                yield f"{p.ref}.{n} 推着 {name}，它的开关（{enable} 号脚）不听复位的"


@rule("没有一只信号脚会被拉到 3.6 V 以上", "手册 29")
def high(b):
    for n in b.parts["U1"].pins if "U1" in b.parts else ():
        for net in line(b, f"U1.{n}") if f"U1.{n}" not in POWER else ():          # 隔着一只小电阻，5 V 一样过得来
            for p, _ in b.on(net, "R"):
                v = volt(b, (p.ends() - {net} or {""}).pop())
                if v > 3.6:
                    yield f"U1.{n}（{net}）被 {p.ref} 拉向 {v:.0f} V"


@rule("每只灯都串着电阻", "XL-5050RGBC 3、15")
def lamps(b):
    for p in b.parts.values():
        if p.kind == "D":
            for n in ("1", "2", "3") if len(p.pins) == 6 else ("1",):
                mate = str(int(n) + 3) if len(p.pins) == 6 else "2"
                if not any(b.on(p.pins[k], "R") for k in (n, mate) if p.pins[k] not in ("", "GND") and not volt(b, p.pins[k])):
                    yield f"{p.ref} 的 {n} 号脚这一路没有电阻，只有晶体管自己拦着电流"


# ──────────────── 打印 ────────────────
def run(b):
    """[(名字, 规矩, 出处, [不满足的地方])]"""
    return [(name, text, source, list(f(b))) for name, text, source, f in RULES]


def steps():
    """data/steps.txt：每一步的名字，和这一步放上去的器件。C10-C18 是一串。"""
    out = []
    for row in (HERE / "data" / "steps.txt").read_text(encoding="utf-8").splitlines():
        if row and not row.startswith("#"):
            name, refs = row.split("|")
            full = []
            for r in refs.split():
                a, _, z = r.partition("-")
                kind, lo = re.match(r"([A-Z]+)(\d+)", a).groups()
                full += [f"{kind}{k}" for k in range(int(lo), int(z.lstrip(kind) or lo) + 1 if z else int(lo) + 1)]
            out.append((name.strip(), full))
    return out


def grow(b):
    """每一步：放上去多少，单子上还剩哪几条。"""
    have, out = [], []
    for name, refs in steps():
        have += refs
        out.append({"name": name, "parts": len(have), "bad": [t[1] for t in run(b.changed(only=have)) if t[3]]})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--net", default=G1)
    for name in ("--only", "--without", "--swap", "--cut", "--edit"):
        ap.add_argument(name, nargs="+", default=[])
    ap.add_argument("--grow", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    b = load(a.net).changed(a.only, a.without, a.swap, a.cut, a.edit)
    if a.grow:
        table = grow(b)
        if a.json:
            print(json.dumps(table, ensure_ascii=False))
            return
        old = []
        for k, s in enumerate(table):
            gone = [t for t in old if t not in s["bad"]]
            print(f"{k}  {s['name']}：桌上 {s['parts']} 个器件，还有 {len(s['bad'])} 条不满足")
            for t in gone:
                print(f"      划掉  {t}")
            for t in s["bad"] if k in (0, len(table) - 1) else [t for t in s["bad"] if t not in old]:
                print(f"      {'缺着' if k == 0 else '多出'}  {t}")
            old = s["bad"]
        sys.exit(bool(old))
    result = run(b)
    if a.json:
        print(json.dumps(result, ensure_ascii=False))
        return
    for _, text, source, bad in result:
        print(f"  {'不对' if bad else 'ok  '}  {text}（{source}）")
        for t in bad:
            print(f"          {t}")
    n = sum(bool(t[3]) for t in result)
    print(f"{len(b.parts)} 个器件，{len(b.nets)} 个网络，{len(result)} 条规矩：" + (f"{n} 条不满足" if n else "全部满足"))
    if not n:
        print("还有三条，G1 明知没有做到，程序也不查：")
        for text, source, why in UNMET:
            print(f"  {text}（{source}）：{why}")
    sys.exit(bool(n))


if __name__ == "__main__":
    main()
