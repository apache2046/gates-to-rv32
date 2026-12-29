"""这一章拿来比摆放的几份网表。同一份网表交给两边去摆，差别就只剩下坐标。

    add_tool     32 位加法器，RTL 只写一个 +，工具图快综合出来的        add_tree   同一个加法器，用反相门一级一级搭的 Sklansky 前缀树
    mul_area     16 × 16 乘法器，RTL 只写一个 *，省面积的配方            mul_fast   图快的配方（两千九百个小单元）
    mul_fa       部分积用库里的全加器压成两行（Dadda），最后一次加法交给工具
    decoder      处理器的译码器：看不出“位”的零碎逻辑

    python3 circuits.py                  每份多少单元、多大、多快（没有算连线），并检查功能
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402

N, M = 32, 16


def sklansky() -> dict:
    """每一级一次并掉一倍的位数。只用反相的门：这一级收低有效、出高有效，下一级反过来，省掉一半反相器。"""
    t = C.Net("add32", a=("input", N), b=("input", N), s=("output", N + 1))
    half = [t.xor2_1(x, y) for x, y in zip(t.a, t.b)]
    g = [{0: t.nand2_1(x, y)} for x, y in zip(t.a, t.b)]                       # 极性 → 线；0 是低有效
    p = [{0: t.nor2_1(x, y)} for x, y in zip(t.a, t.b)]

    def get(sig: dict, pol: int) -> int:
        if pol not in sig:
            sig[pol] = t.inv_1(sig[1 - pol])
        return sig[pol]

    d = 1
    while d < N:
        old_g, old_p = [dict(x) for x in g], [dict(x) for x in p]
        for i in range(N):
            if i // d % 2:                                                    # 第 i 位所在的那一段，并上紧挨着的低一段
                j = i // d * d - 1
                pol = next(iter(g[i]))
                gh, ph, gl = get(g[i], pol), get(p[i], pol), get(g[j], pol)
                old_g[i] = {1 - pol: t.a21oi_1(ph, gl, gh) if pol else t.o21ai_1(ph, gl, gh)}
                if j >= d:
                    pl = get(p[j], pol)
                    old_p[i] = {1 - pol: t.nand2_1(ph, pl) if pol else t.nor2_1(ph, pl)}
                else:
                    old_p[i] = {}
        for i in range(N):
            if i // d % 2:
                g[i], p[i] = old_g[i], old_p[i]
        d *= 2
    t.s[0] = half[0]
    for i in range(1, N):
        t.s[i] = t.xor2_1(half[i], g[i - 1][1]) if 1 in g[i - 1] else t.xnor2_1(half[i], g[i - 1][0])
    t.s[N] = get(g[N - 1], 1)
    return t.module()


ADD, MUL, FA = "asic/hand/place/rtl/add32.sv", "asic/hand/place/rtl/mul16.sv", "asic/hand/place/rtl/mul16_fa.sv"
DEC = ["cpu/common/alu_pkg.sv", "cpu/common/rv_pkg.sv", "cpu/common/decoder.sv"]
MAKE = {
    "add_tool": lambda: J.tool("place_add", ADD, "add32", "speed", 1000),
    "add_tree": sklansky,
    "mul_area": lambda: J.tool("place_mul", MUL, "mul16", "area", 1000),
    "mul_fast": lambda: J.tool("place_mul", MUL, "mul16", "speed", 3000),
    "mul_fa": lambda: J.tool("place_mulfa", FA, "mul16", "speed", 1000),
    "decoder": lambda: J.tool("place_dec", DEC, "decoder", "speed", 1000),
}
WANT = {"add": lambda v: {"s": v["a"] + v["b"]}, "mul": lambda v: {"p": v["a"] * v["b"]}}
_done: dict = {}


def kept(name: str, sources, make) -> dict:
    """网表做一次就存进 build/nets/，源文件变了才重做。同一份网表要布局几十次，必须一个单元也不差。"""
    h = hashlib.sha256("".join((J.ROOT / s).read_text(encoding="utf-8") for s in ([sources] if isinstance(sources, str) else sources)).encode()).hexdigest()[:8]
    f = HERE / "build" / "nets" / f"{name}_{h}.json"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(make()), encoding="utf-8")
    return json.loads(f.read_text(encoding="utf-8"))


SRC = {"add_tool": ADD, "mul_area": MUL, "mul_fast": MUL, "mul_fa": FA, "decoder": DEC}


def get(name: str) -> dict:
    if name not in _done:
        _done[name] = sklansky() if name == "add_tree" else kept(name, SRC[name], MAKE[name])
    return _done[name]


def fa_text() -> str:
    """生成 rtl/mul16_fa.sv：部分积矩阵，用库里的全加器、半加器按 Dadda 的次序压到每列最多两个，最后一行加法留给工具。"""
    col, out, k = [[] for _ in range(2 * M)], [], 0
    for i in range(M):
        for j in range(M):
            col[i + j].append(f"pp[{i}][{j}]")
    for height in (13, 9, 6, 4, 3, 2):
        for w in range(2 * M):
            while len(col[w]) > height:
                n = 2 if len(col[w]) == height + 1 else 3
                ins, col[w] = col[w][:n], col[w][n:]
                pins = ", ".join(f".{p}({x})" for p, x in zip(("A", "B", "CIN"), ins))
                out.append(f"    logic s{k}, c{k};  sky130_fd_sc_hd__{'ha_1' if n == 2 else 'fa_1'} u{k} ({pins}, .SUM(s{k}), .COUT(c{k}));")
                col[w].append(f"s{k}")
                if w + 1 < 2 * M:
                    col[w + 1].append(f"c{k}")
                k += 1
    x, y = (", ".join(c[q] if len(c) > q else "1'b0" for c in reversed(col)) for q in (0, 1))
    return ("// 由 circuits.py 生成：16 × 16 乘法器，部分积用库里的全加器压到两行，最后一次加法交给综合工具\n"
            f"module mul16 (input logic [{M - 1}:0] a, b, output logic [{2 * M - 1}:0] p);\n    logic [{M - 1}:0][{M - 1}:0] pp;\n    for (genvar i = 0; i < {M}; i++) begin : g assign pp[i] = b & {{{M}{{a[i]}}}}; end\n"
            + "\n".join(out) + f"\n    assign p = {{{x}}} + {{{y}}};\nendmodule\n")


if __name__ == "__main__":
    f = HERE / "rtl/mul16_fa.sv"
    if not f.exists() or f.read_text(encoding="utf-8") != fa_text():
        f.write_text(fa_text(), encoding="utf-8")
    bad = 0
    for n in sys.argv[1:] or MAKE:
        m = get(n)
        if n == "decoder":
            ok, say = J.prove(m, DEC, "decoder")
        else:
            say = J.check(m, WANT[n[:3]])
            ok = say is None
        bad += not ok
        pins = sum(len(c["connections"]) for c in m["cells"].values())
        print(f"{'PASS' if ok else 'FAIL'}  {n:<10}{len(m['cells']):>6} 个单元{C.area(m):>8.0f} µm²{J.timing(m):>7.0f} ps  每格 {pins / (C.area(m) / 1.2512):.2f} 只脚  {'' if ok else say}")
    sys.exit(bool(bad))
