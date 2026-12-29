"""这一章自己画的单元：电路、棍棒图、引脚、功能。版图是布线程序走出来以后存进 layouts/ 的，一行一个矩形，可以手改。

    python3 cells.py                     列出所有单元
    python3 cells.py draw 名字           照存好的棍棒图和随机种子重新布线一次，和 layouts/ 里的比
    python3 cells.py search 名字 [格数]  从头找：换次序、换空当、换种子，一直到布通为止（JOBS=几个一起跑，TIME=最多几秒），找到就存
    python3 cells.py build               layouts/ → out/hand.gds、hand.lef、hand.spice、hand.v
    python3 cells.py check [名字 …]      设计规则、版图对网表、和库里的单元挨着放
    python3 cells.py measure 角 [名字 …] 用 ngspice 量，结果存进 data/（一个单元几分钟；JOBS=几个一起跑）
    python3 cells.py lib                 data/ → out/hand_tt.lib 等
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from stick import SITE, Cell, merge_lines  # noqa: E402

LAYOUTS, OUT = HERE / "layouts", HERE / "out"


# ───────────────────────── 四个字、一位、两个读口 ─────────────────────────
def rf_word(k: int) -> list[str]:
    """第 k 个字的这一位，左右对称：中间是存储（两个反相器咬成环，两只 N 管从 D、DN 写进来），两头各一个三态的读口。"""
    return (f"ZB [RBN{k}/RB{k}] - [q{k}] V [q{k}] m{k} [./W{k}] -/D || -/DN [./W{k}] q{k} [m{k}] V [m{k}] - [RAN{k}/RA{k}] ZA").split()


def rf_stick(words: int, room: float) -> str:
    """一个字正着放，下一个字反过来放，两个字合用一个位线接触。room：给合用的接触两边各多留多少 µm。"""
    out: list[str] = []
    for k in range(words):
        w = rf_word(k) if k % 2 == 0 else rf_word(k)[::-1]
        out = out[:-1] + [f">{room}", out[-1], f">{room}"] + w[1:] if out else w
    return " ".join(out)


RF_PINS = {"D": "in", "DN": "in", **{f"{a}{k}": "in" for k in range(4) for a in ("W", "RA", "RAN", "RB", "RBN")}, "ZA": "tri", "ZB": "tri"}

# ───────────────────────── 输出反相的全加器 ─────────────────────────
# 左半边算进位，右半边算和。x、y、z、w 是上下两半各自的中间点。A、B 可以对调，两半可以对调，写出几种让搜索程序去挑
FA_PINS = {"A": "in", "B": "in", "CI": "in", "CON": "out", "SN": "out"}
FA_STICKS = ["x/y [B] V [A] x/y [CI] CON [B] - [A] V [A] z/w [B] V [CI] z/w [CON] SN [CI] - [B] - [A] V",
             "x/y [B] V [A] x/y [CI] CON [A] - [B] V [B] z/w [A] V [CI] z/w [CON] SN [CI] - [A] - [B] V",
             "x/y [A] V [B] x/y [CI] CON [A] - [B] V [B] z/w [A] V [CI] z/w [CON] SN [CI] - [A] - [B] V",
             "V [B] - [A] - [CI] SN [CON] z/w [CI] V [A] z/w [B] V [B] - [A] CON [CI] x/y [A] V [B] x/y",
             "V [B] - [A] - [CI] SN [CON] z/w [CI] V [B] z/w [A] V [A] - [B] CON [CI] x/y [A] V [B] x/y"]


# ───────────────────────── 几位合用一对时钟反相器的触发器：棍棒图排得出，还没有布通过，所以没有版图 ─────────────────────────
def ff_bit(i: int) -> str:
    """一位主从触发器，不带时钟反相器：k 和时钟同相，kb 反相。"""
    return f"[D{i}] x{i} [k/kb] m{i} [kb/k] - [n{i}] V [m{i}] n{i} [kb/k] s{i} [k/kb] - [t{i}] V [s{i}] t{i} || Q{i} [t{i}:0.52,0.79] >0.03 V"


def ff_stick(bits: int, clock: str) -> str:
    """clock：时钟反相器的棍棒图，放在正中间。"""
    left, right = [ff_bit(i) for i in range(bits // 2)], [ff_bit(i) for i in range(bits // 2, bits)]
    return "V " + " >0.03 ".join(left) + f" >0.03 {clock} " + " >0.03 ".join(right)


FF_CLOCK = ["[CK] kb || k [kb] V", "[CK:0.42,0.64] kb || k [kb:0.42,0.64] V"]
FF_PINS = lambda n: {**{f"D{i}": "in" for i in range(n)}, "CK": "in", **{f"Q{i}": "out" for i in range(n)}}

# ───────────────────────── 库里也有的门，窄一格 ─────────────────────────
# 管子和库里的一样宽，扩散区一处也不断开。名字、引脚、功能都照库里的来，综合工具自己就会用。功能写成 Liberty 的式子
GATES = {
    "a22oi_1": ("A1 A2 B1 B2", "!((A1&A2)|(B1&B2))", "n/V [A1] V/- [A2] n/Y [B1] Y/- [B2] n/V", "两个与再或非"),
    "a211oi_1": ("A1 A2 B1 C1", "!((A1&A2)|B1|C1)", "n/V [A1] V/- [A2] n/Y [B1] -/V [C1] Y", "一个与，再三个或非"),
    "o211ai_1": ("A1 A2 B1 C1", "!((A1|A2)&B1&C1)", "V/n [A1] -/V [A2] Y/n [B1] V/- [C1] Y", "一个或，再三个与非"),
    "o31ai_1": ("A1 A2 A3 B1", "!((A1|A2|A3)&B1)", "V [A1] -/n [A2] -/V [A3] Y/n [B1] V/Y", "三个或，再与非"),
}

CELLS = {
    "hand__nand2_1": dict(sticks=["V [A] Y/- [B] V/Y"], pins={"A": "in", "B": "in", "Y": "out"}, wn=0.65, wp=1.0, sites=3, kind="nand2", note="练手：和库里的 nand2_1 一样的管子、一样宽，只是自己画"),
    "hand__rf4r2_1": dict(sticks=[rf_stick(4, 0.16)], pins=RF_PINS, wn=0.48, wp=0.62, sites=36, trunks={"DN": 500, "ZA": 2220, "ZB": 1880}, kind="rf4", note="寄存器堆的四个字、一位，带两个读口"),
    "hand__fan_1": dict(sticks=FA_STICKS, pins=FA_PINS, wn=0.42, wp=0.64, sites=13, kind="fan", note="全加器，两个输出都是反相的"),
    "hand__dff4_1": dict(sticks=[ff_stick(4, c) for c in FF_CLOCK], pins=FF_PINS(4), wn=0.42, wp=0.42, sites=54, kind="dff", note="四位触发器，合用一对时钟反相器"),
    "hand__dff2_1": dict(sticks=[ff_stick(2, c) for c in FF_CLOCK], pins=FF_PINS(2), wn=0.42, wp=0.42, sites=28, kind="dff", note="两位触发器，合用一对时钟反相器"),
}
for _n, (_ins, _f, _stick, _zh) in GATES.items():
    CELLS[f"hand__{_n}"] = dict(sticks=[_stick], pins={**{p: "in" for p in _ins.split()}, "Y": "out"}, wn=0.65, wp=1.0, sites=5, kind="gate", func=_f, note=f"{_zh}；库里的要 6 格")


def options(name: str) -> dict:
    return {k: v for k, v in CELLS[name].items() if k in ("wn", "wp", "trunks")}


def find(name: str, sites: int = 0) -> bool:
    """SIZE=0.42,0.64 换一种晶体管宽度试试，这时结果存进 build/found/，不动 layouts/。"""
    import os
    import search
    k, opt, size = CELLS[name], options(name), os.environ.get("SIZE", "")
    if size:
        opt["wn"], opt["wp"] = map(float, size.split(","))
    c = search.find(name, k["sticks"], k["pins"], sites or k["sites"], tries=100000, iters=int(os.environ.get("ITERS") or 150), seconds=float(os.environ.get("TIME") or 600), seed=int(os.environ.get("SEED") or 1),
                    press=(1.08, 0.4), **opt)
    if not c:
        b = search.find.best
        print(f"{name}：{b.sites} 格没有布通，最好的一次还撞 {b.left} 处")
        return False
    print("存进", store(c, HERE / "build" / "found" / f"{name}_{size.replace(',', '_')}_{c.sites}.txt" if size else None).relative_to(HERE), f"：{c.sites} 格")
    return True


def draw(name: str) -> bool:
    """同一个种子应当布出同样的线。换一种 C++ 标准库，打乱次序的办法不同，结果也会不同，那时只看布不布得通。"""
    old = load(name)
    c = Cell(name, old.stick, CELLS[name]["pins"], sites=old.sites, seed=old.seed, iters=old.iters, press=(1.08, 0.4), **options(name))
    ok = c.route(quiet=False)
    if ok:
        same = lines(c) == lines(old)
        print(f"{'和存着的那一份一模一样' if same else '布通了，走法和存着的那一份不同'}")
    return ok


def lines(c: Cell) -> list[str]:
    """布好的线并成长条。每行：层 网 左 下 右 上，单位 nm。"""
    nets: dict[tuple, list] = {}
    for layer, net, r in c.wires:
        nets.setdefault((layer, net), []).append(r)
    return [f"{layer:<7}{net:<6}" + "".join(f"{v:>7}" for v in r) for (layer, net), rs in sorted(nets.items()) for r in sorted(merge_lines(rs))]


def store(c: Cell, f: Path | None = None) -> Path:
    f = f or LAYOUTS / f"{c.name}.txt"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(f"# {c.name}：棍棒图，和晶体管之间的连线。连线一行一个矩形（层 网 左 下 右 上，nm），可以手改；晶体管、接触、阱由棍棒图算出来\n"
                 f"stick  {c.stick}\nsize   {c.sites} 格  种子 {c.seed}  轮数 {c.iters}\n" + "\n".join(lines(c)) + "\n", encoding="utf-8")
    return f


def read(text: str, name: str, spec: dict) -> Cell:
    """版图文件的内容 → Cell。spec：引脚和默认的管宽。"""
    rows = text.split("\n")
    stick = next(x[7:] for x in rows if x.startswith("stick"))
    size = next(x.split() for x in rows if x.startswith("size"))
    c = Cell(name, stick, spec["pins"], sites=int(size[1]), seed=int(size[4]), iters=int(size[6]), **{k: v for k, v in spec.items() if k in ("wn", "wp", "trunks", "note")})
    c.wires = [(p[0], p[1], tuple(map(int, p[2:6]))) for p in (x.split() for x in rows) if len(p) == 6 and p[0] in ("poly", "li1", "met1", "licon1", "mcon")]
    return c


def load(name: str) -> Cell:
    f = LAYOUTS / f"{name}.txt"
    if not f.exists():
        sys.exit(f"{name} 还没有版图：python3 cells.py search {name}")
    c = read(f.read_text(encoding="utf-8"), name, CELLS[name])
    c.kind = CELLS[name]["kind"]
    return c


VERILOG = {
    "rf4": """// 四个字、一位：W 高的时候写进去，RA、RB 各选一个字读出来。ZA 是反相的，ZB 不反相；没有选中任何一个字时两根位线都不驱动
module hand__rf4r2_1 (D, DN, W0, RA0, RAN0, RB0, RBN0, W1, RA1, RAN1, RB1, RBN1, W2, RA2, RAN2, RB2, RBN2, W3, RA3, RAN3, RB3, RBN3, ZA, ZB);
    input D, DN, W0, RA0, RAN0, RB0, RBN0, W1, RA1, RAN1, RB1, RBN1, W2, RA2, RAN2, RB2, RBN2, W3, RA3, RAN3, RB3, RBN3;
    output ZA, ZB;
    reg [3:0] q;
    reg bad0, bad1, bad2, bad3;                             // 数据在写脉冲关上的前后动了，或者脉冲太窄：仿真器把它翻一下（不许写成向量的一位）
    wire [3:0] w = {W3, W2, W1, W0}, ra = {RA3, RA2, RA1, RA0}, ran = {RAN3, RAN2, RAN1, RAN0}, rb = {RB3, RB2, RB1, RB0}, rbn = {RBN3, RBN2, RBN1, RBN0};
    wire good = D ^ DN;
    genvar k;
    generate
        for (k = 0; k < 4; k = k + 1) begin : word
            always @(w[k] or D or DN) if (w[k]) q[k] = good ? D : 1'bx;
            bufif1 (ZA, ra[k] === !ran[k] ? !q[k] : 1'bx, ra[k] || !ran[k]);
            bufif1 (ZB, rb[k] === !rbn[k] ? q[k] : 1'bx, rb[k] || !rbn[k]);
        end
    endgenerate
`ifndef SYNTHESIS
    always @(bad0) q[0] = 1'bx;
    always @(bad1) q[1] = 1'bx;
    always @(bad2) q[2] = 1'bx;
    always @(bad3) q[3] = 1'bx;
`endif
    specify                                                 // 延迟由 SDF 填
        (D => ZA) = (0, 0); (DN => ZA) = (0, 0); (D => ZB) = (0, 0); (DN => ZB) = (0, 0);
        (W0 => ZA) = (0, 0); (W1 => ZA) = (0, 0); (W2 => ZA) = (0, 0); (W3 => ZA) = (0, 0);
        (W0 => ZB) = (0, 0); (W1 => ZB) = (0, 0); (W2 => ZB) = (0, 0); (W3 => ZB) = (0, 0);
        (RA0 => ZA) = (0, 0, 0, 0, 0, 0); (RA1 => ZA) = (0, 0, 0, 0, 0, 0); (RA2 => ZA) = (0, 0, 0, 0, 0, 0); (RA3 => ZA) = (0, 0, 0, 0, 0, 0);
        (RAN0 => ZA) = (0, 0, 0, 0, 0, 0); (RAN1 => ZA) = (0, 0, 0, 0, 0, 0); (RAN2 => ZA) = (0, 0, 0, 0, 0, 0); (RAN3 => ZA) = (0, 0, 0, 0, 0, 0);
        (RB0 => ZB) = (0, 0, 0, 0, 0, 0); (RB1 => ZB) = (0, 0, 0, 0, 0, 0); (RB2 => ZB) = (0, 0, 0, 0, 0, 0); (RB3 => ZB) = (0, 0, 0, 0, 0, 0);
        (RBN0 => ZB) = (0, 0, 0, 0, 0, 0); (RBN1 => ZB) = (0, 0, 0, 0, 0, 0); (RBN2 => ZB) = (0, 0, 0, 0, 0, 0); (RBN3 => ZB) = (0, 0, 0, 0, 0, 0);
        $setuphold(negedge W0, posedge D, 0, 0, bad0); $setuphold(negedge W0, negedge D, 0, 0, bad0); $setuphold(negedge W0, posedge DN, 0, 0, bad0); $setuphold(negedge W0, negedge DN, 0, 0, bad0); $width(posedge W0, 0, 0, bad0);
        $setuphold(negedge W1, posedge D, 0, 0, bad1); $setuphold(negedge W1, negedge D, 0, 0, bad1); $setuphold(negedge W1, posedge DN, 0, 0, bad1); $setuphold(negedge W1, negedge DN, 0, 0, bad1); $width(posedge W1, 0, 0, bad1);
        $setuphold(negedge W2, posedge D, 0, 0, bad2); $setuphold(negedge W2, negedge D, 0, 0, bad2); $setuphold(negedge W2, posedge DN, 0, 0, bad2); $setuphold(negedge W2, negedge DN, 0, 0, bad2); $width(posedge W2, 0, 0, bad2);
        $setuphold(negedge W3, posedge D, 0, 0, bad3); $setuphold(negedge W3, negedge D, 0, 0, bad3); $setuphold(negedge W3, posedge DN, 0, 0, bad3); $setuphold(negedge W3, negedge DN, 0, 0, bad3); $width(posedge W3, 0, 0, bad3);
    endspecify
endmodule
""",
    "nand2": """module hand__nand2_1 (input A, input B, output Y);
    assign Y = ~(A & B);
    specify (A => Y) = (0, 0); (B => Y) = (0, 0); endspecify
endmodule
""",
    "fan": """// 全加器，进位和“和”都是反相的
module hand__fan_1 (input A, input B, input CI, output CON, output SN);
    assign CON = ~((A & B) | (CI & (A | B)));
    assign SN = ~(A ^ B ^ CI);
    specify (A => CON) = (0, 0); (B => CON) = (0, 0); (CI => CON) = (0, 0); (A => SN) = (0, 0); (B => SN) = (0, 0); (CI => SN) = (0, 0); endspecify
endmodule
""",
}


def gate_model(name: str) -> str:
    ins = [p for p, w in CELLS[name]["pins"].items() if w == "in"]
    return (f"module {name} ({', '.join('input ' + p for p in ins)}, output Y);\n    assign Y = {CELLS[name]['func'].replace('!', '~')};\n"
            f"    specify {' '.join(f'({p} => Y) = (0, 0);' for p in ins)} endspecify\nendmodule\n")


# ───────────────────────── 量，写成 Liberty ─────────────────────────
FA_FUNC = {"CON": "~(A&B|CI&(A|B))", "SN": "~(A^B^CI)"}
DATA = HERE / "data"


def measure(name: str, corner: str) -> Path:
    import json
    import time
    kind, t0 = CELLS[name]["kind"], time.time()
    if kind == "rf4":
        import char_rf
        m = char_rf.characterise(name, CELLS[name]["pins"], corner)
    else:
        import char
        m = char.comb(name, {"Y": "~(A&B)"} if kind == "nand2" else {"Y": CELLS[name]["func"].replace("!", "~")} if kind == "gate" else FA_FUNC, [p for p, w in CELLS[name]["pins"].items() if w == "in"], corner)
    m["layout"] = fingerprint(name)
    short = lambda x: [short(y) for y in x] if isinstance(x, list) else {k: short(y) for k, y in x.items()} if isinstance(x, dict) else float(f"{x:.4g}") if isinstance(x, float) else x
    DATA.mkdir(exist_ok=True)
    f = DATA / f"{name}_{corner}.json"
    f.write_text(json.dumps(short(m), separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{name} {corner}：{time.time() - t0:.0f} 秒 → {f.relative_to(HERE)}")
    return f


def fingerprint(name: str) -> str:
    """量的是哪一版的版图。版图改了，旧的数就作废。"""
    import hashlib
    return hashlib.sha256("\n".join(lines(load(name)) + [load(name).stick]).encode()).hexdigest()[:12]


def liberty(corner: str) -> Path | None:
    import json
    import liberty as L
    out = []
    for n in CELLS:
        f = DATA / f"{n}_{corner}.json"
        if not f.exists() or not (LAYOUTS / f"{n}.txt").exists() or CELLS[n]["kind"] == "nand2":            # 练手的那个不进 .lib，免得工具拿它当新单元用
            continue
        m, c = json.loads(f.read_text(encoding="utf-8")), load(n)
        if m["layout"] != fingerprint(n):
            print(f"  {n} 的版图在量过以后改了，{corner} 的数作废：python3 cells.py measure {corner} {n}")
            continue
        area, pins = c.width * 2.72 / 1000, CELLS[n]["pins"]
        if c.kind == "rf4":
            w = range(4)
            m["own_slews"] = [0.02, 1.2]                          # 写一次、翻一位，单元自己花的能量，记在 W 脚上；数据是随机的，一半的时候会翻
            m["own"] = {f"W{k}": {"rise": [m["flip"] / 2] * 2, "fall": [0.0, 0.0]} for k in w}
            seq = {"latch": [(f"IQ{k}", f"W{k}", "D") for k in w], "clock": [f"W{k}" for k in w], "three": {"ZA": "!(" + "|".join(f"RA{k}" for k in w) + ")", "ZB": "!(" + "|".join(f"RB{k}" for k in w) + ")"}}
            func = {"ZA": "|".join(f"(RA{k}&!IQ{k})" for k in w), "ZB": "|".join(f"(RB{k}&IQ{k})" for k in w)}
        elif c.kind == "gate":
            seq, func = {}, {"Y": CELLS[n]["func"]}
        else:
            seq, func = {}, {"CON": "!((A&B)|(CI&(A|B)))", "SN": "!(A^B^CI)"}
        out.append(L.cell(m, area, pins, seq, func))
    if not out:
        return None
    L.write(out, OUT / f"hand_{corner}.lib", corner)
    print(f"out/hand_{corner}.lib：{len(out)} 个单元")
    return OUT / f"hand_{corner}.lib"


def build(names: list[str] | None = None) -> None:
    import views
    cells = [load(n) for n in (names or CELLS) if (LAYOUTS / f"{n}.txt").exists()]
    views.save(cells, OUT, "hand")
    (OUT / "hand.v").write_text("// 自己画的单元的仿真模型\n`timescale 1ns/1ps\n" + "\n".join(gate_model(c.name) if c.kind == "gate" else VERILOG[c.kind] for c in cells if c.kind in VERILOG or c.kind == "gate"), encoding="utf-8")
    print(f"out/：{len(cells)} 个单元：" + "，".join(f"{c.name} {c.sites} 格 {c.width * 2.72 / 1000:.2f} µm²" for c in cells))


def function(c: Cell) -> list[str]:
    """画的是不是想要的电路。存储单元有状态，由 char_rf.py 真的写、真的读来查。"""
    import switch
    f = {"nand2": {"Y": "~(A&B)"}, "fan": FA_FUNC, "gate": {"Y": CELLS[c.name].get("func", "")}}.get(c.kind)
    return switch.wrong(c.devices, [p for p, w in c.pins.items() if w == "in"], f) if f else []


def check(names: list[str]) -> int:
    import klay
    import verify
    bad, gds = 0, OUT / "hand.gds"
    have = [n for n in CELLS if (LAYOUTS / f"{n}.txt").exists()]
    alone = klay.split(gds, names or have)
    for n in names or have:
        f = function(load(n))
        bad += bool(f)
        if f:
            print(f"FAIL  {n}：不是想要的电路，{len(f)} 种输入不对" + "".join("\n      " + w for w in f[:4]))
        d, why = verify.drc(gds, n)
        ok, say = verify.lvs(gds, OUT / "hand.spice", n)
        k = klay.errors(alone[n])
        bad += bool(d or k) or not ok
        print(f"{'PASS' if not d and not k and ok else 'FAIL'}  {n}：设计规则 Magic {d} 处、KLayout {len(k)} 条，版图和网表{'一致' if ok else '不一致'}（{say}）" + "".join("\n      " + w for w in [*why, *k]), flush=True)
    wide = {n: load(n).sites for n in have}
    for seed in (1, 2):
        d, why, f = verify.neighbours(gds, wide, seed)
        k = klay.errors(klay.split(f, [f.stem], [verify.ref_gds(), gds])[f.stem])
        bad += bool(d or k)
        print(f"{'PASS' if not d and not k else 'FAIL'}  和库里的单元混着摆五行（第 {seed} 种摆法）：设计规则 Magic {d} 处、KLayout {len(k)} 条" + "".join("\n      " + w for w in [*why, *k]), flush=True)
    return bad


def truth(f: Path, name: str) -> int:
    """一个版图文件，规则查一遍，再当成开关算一遍：它是不是 name 该有的功能。"""
    import rules
    c = read(f.read_text(encoding="utf-8"), name, CELLS[name])
    c.kind = CELLS[name].get("kind", "gate")
    r, w = rules.check(c), function(c)
    print(f"{f.name}，应当是 {name}，Y = {CELLS[name].get('func', '')}")
    print(f"{'FAIL' if r else 'PASS'}  常用的规则、断线、短路：{len(r)} 处" + "".join("\n      " + x for x in r[:6]))
    print(f"{'FAIL' if w else 'PASS'}  开关模型：{len(w)} 种输入不对" + "".join("\n      " + x for x in w[:8]))
    return 2 if r or w else 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["truth"]:
        return truth(HERE / argv[1], argv[2])
    if argv[:1] == ["search"]:
        return 0 if find(argv[1], int(argv[2]) if len(argv) > 2 else 0) else 1
    if argv[:1] == ["draw"]:
        return 0 if all([draw(n) for n in argv[1:]]) else 1
    if argv[:1] == ["measure"]:
        for n in argv[2:] or [n for n in CELLS if (LAYOUTS / f"{n}.txt").exists()]:
            measure(n, argv[1])
        return 0
    if argv[:1] == ["lib"]:
        return 0 if any([liberty(c) for c in ("tt", "ss", "ff")]) else 1
    if argv[:1] == ["build"]:
        build()
        return 0
    if argv[:1] == ["check"]:
        return 1 if check(argv[1:]) else 0
    for n, k in CELLS.items():
        if (LAYOUTS / f"{n}.txt").exists():
            c = load(n)
            print(f"{n:<18}{c.sites:>3} 格  {len(c.devices):>3} 个晶体管  {k['note']}\n    {c.stick}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
