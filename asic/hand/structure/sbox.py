"""AES 的 S 盒：同一个 8 进 8 出的函数，三种写法。

    python3 sbox.py rtl          生成 rtl/ 里的几份 RTL：一张 256 行的表，和几份由“异或、与”写成的公式
    python3 sbox.py front        工具从表出发、工具从公式出发、自己挑单元再打磨，三边的成绩（要跑很久，结果录在 rec/）

公式来自 NIST 电路复杂度项目公开的目录（data/slp/，出处见 data/slp/SOURCE.txt）。128 个门的那份是 Boyar 和 Peralta 的，
其余九份是 2026 年 10 月、11 月放上去的，NIST 说明：用基于大语言模型的推理模型搜索得来。每一份都是一串
“XOR t1 x1 x4”这样的直线程序。这里读进来，先对着 FIPS 197 的定义把 256 个输入全部算一遍。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import cellnet as C  # noqa: E402

SLP = HERE / "data/slp"


# ───────────────────────── 定义：在有限域里求倒数，再做一次仿射变换 ─────────────────────────
def mul(a: int, b: int) -> int:
    """GF(2^8) 里的乘法，模 x^8 + x^4 + x^3 + x + 1。"""
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = a << 1 ^ (0x11B if a & 0x80 else 0)
        b >>= 1
    return r


def _sbox() -> list[int]:
    out = []
    for x in range(256):
        inv = next((y for y in range(256) if mul(x, y) == 1), 0)
        s = 0
        for i in range(8):
            bit = 0x63 >> i & 1
            for k in (0, 4, 5, 6, 7):
                bit ^= inv >> (i + k) % 8 & 1
            s |= bit << i
        out.append(s)
    return out


SBOX = _sbox()
assert SBOX[:4] == [0x63, 0x7C, 0x77, 0x7B] and SBOX[0x53] == 0xED                # FIPS 197 里举的例子
INV = [SBOX.index(y) for y in range(256)]


# ───────────────────────── 直线程序 ─────────────────────────
def read_slp(path: Path) -> list[tuple]:
    """[(门, 输出, 输入…)]，输入统一叫 x0 – x7（目录里 x0 是最高位），输出 y0 – y7。"""
    text, prog = path.read_text(encoding="utf-8"), []
    for op, *names in re.findall(r"^(XOR|XNOR|AND|NOT)[ \t]+(\w+)[ \t]+(\w+)(?:[ \t]+(\w+))?", text, re.M):
        names = [re.sub(r"^S(\d)$", r"y\1", re.sub(r"^U(\d)$", r"x\1", n)) for n in names if n]
        prog.append(("NOT", *names[:2]) if (op, names[-1]) == ("XNOR", "0") else (op, *names))        # 目录里有一处把取反写成了和 0 的同或
    return prog


def run_slp(prog: list[tuple], both: bool = False) -> list[int]:
    """每根线是一个 256 位的大整数，第 k 位是输入为 k 时的值。both：多一个输入 c，是 0 算 S 盒、是 1 算它的反函数，返回 512 个值。"""
    n = 9 if both else 8
    full = (1 << (1 << n)) - 1
    v = {f"x{i}": sum(1 << k for k in range(1 << n) if k >> (7 - i) & 1) for i in range(8)}
    if both:
        v["c"] = sum(1 << k for k in range(1 << n) if k >> 8 & 1)
    for op, y, a, *b in prog:
        x = v[a]
        v[y] = {"NOT": lambda: full ^ x, "AND": lambda: x & v[b[0]], "XOR": lambda: x ^ v[b[0]], "XNOR": lambda: full ^ x ^ v[b[0]]}[op]()
    return [sum((v[f"y{i}"] >> k & 1) << (7 - i) for i in range(8)) for k in range(1 << n)]


def slp_rtl(prog: list[tuple], top: str = "sbox", note: str = "", both: bool = False) -> str:
    sign = {"AND": "{} & {}", "XOR": "{} ^ {}", "XNOR": "{} ~^ {}", "NOT": "~{}"}
    name = lambda w: f"x[{7 - int(w[1])}]" if re.fullmatch(r"x\d", w) else f"y[{7 - int(w[1])}]" if re.fullmatch(r"y\d", w) else "inv" if w == "c" else w
    inner = [y for _, y, *_ in prog if not re.fullmatch(r"y\d", y)]
    o = [f"// {note}", f"module {top} (", *(["    input  logic       inv,"] if both else []), "    input  logic [7:0] x,", "    output logic [7:0] y", ");"]
    for i in range(0, len(inner), 12):
        o.append("    logic " + ", ".join(inner[i:i + 12]) + ";")
    o += [f"    assign {name(y)} = {sign[op].format(*map(name, ins))};" for op, y, *ins in prog]
    return "\n".join(o) + "\nendmodule\n"


def rows(table: list[int]) -> list[str]:
    return ["            " + " ".join(f"8'h{k:02x}: y = 8'h{table[k]:02x};" for k in range(i, i + 4)) for i in range(0, 256, 4)]


def table_rtl() -> str:
    return "\n".join(["// AES 的 S 盒，照 FIPS 197 的表写：工具拿到的就是 256 行真值表", "module sbox (", "    input  logic [7:0] x,", "    output logic [7:0] y", ");", "    always_comb begin", "        case (x)", *rows(SBOX),
                      "            default: y = 8'h00;", "        endcase", "    end", "endmodule"]) + "\n"


def both_rtl() -> str:
    """加密用正的，解密用反的：两张表，再二选一。"""
    o = ["// S 盒和它的反函数：两张表，再二选一", "module sbox2 (", "    input  logic       inv,", "    input  logic [7:0] x,", "    output logic [7:0] y", ");", "    logic [7:0] f, g;"]
    for v, t in (("f", SBOX), ("g", INV)):
        o += ["    always_comb begin", "        case (x)", *[r.replace(" y = ", f" {v} = ") for r in rows(t)], f"            default: {v} = 8'h00;", "        endcase", "    end"]
    return "\n".join(o + ["    assign y = inv ? g : f;", "endmodule"]) + "\n"


def programs() -> dict[str, tuple[list[tuple], bool]]:
    """{名字: (直线程序, 是不是正反两用)}，名字里的数是门数。"""
    out = {}
    for f in sorted(SLP.glob("*sbox*")):
        p, both = read_slp(f), "-sel-" in f.name
        if run_slp(p, both) != (SBOX + INV if both else SBOX):
            sys.exit(f"{f.name} 算出来的不是 S 盒")
        out[f"sbox{'2' if both else ''}_{len(p)}"] = (p, both)
    return out


def direct(prog: list[tuple], both: bool = False) -> dict:
    """一个门换一个单元，不动脑筋：打磨的起点。"""
    n = C.Net("sbox2" if both else "sbox", **({"inv": ("input", 1)} if both else {}), x=("input", 8), y=("output", 8))
    v = {f"x{i}": n.x[7 - i] for i in range(8)} | ({"c": n.inv[0]} if both else {})
    for op, y, *a in prog:
        v[y] = {"XOR": n.xor2_1, "XNOR": n.xnor2_1, "AND": n.and2_0, "NOT": n.inv_1}[op](*[v[q] for q in a])
    n.y[:] = [v[f"y{7 - i}"] for i in range(8)]
    return n.module()


def main() -> int:
    if sys.argv[1:] == ["check"]:
        for name, (prog, both) in programs().items():
            lev = {f"x{i}": 0 for i in range(8)} | {"c": 0}
            for op, y, *a in prog:
                lev[y] = max(lev[q] for q in a) + 1
            n = sum(op == "AND" for op, *_ in prog)
            print(f"  {name:<10}{len(prog):>4} 个门：{n:>3} 个与，{len(prog) - n:>4} 个异或一类，最深 {max(lev.values()):>2} 级，{'正反两张表 512' if both else '256'} 种输入全对")
        print("PASS  每一份都和 FIPS 197 的定义一样")
        return 0
    if sys.argv[1:] == ["rtl"]:
        (HERE / "rtl").mkdir(exist_ok=True)
        (HERE / "rtl/sbox_table.sv").write_text(table_rtl(), encoding="utf-8")
        (HERE / "rtl/sbox2_table.sv").write_text(both_rtl(), encoding="utf-8")
        for name, (prog, both) in programs().items():
            (HERE / f"rtl/{name}.sv").write_text(slp_rtl(prog, "sbox2" if both else "sbox", f"S 盒{'和它的反函数' if both else ''}的公式，{len(prog)} 个门。由 sbox.py 从 data/slp/ 生成", both), encoding="utf-8")
            print(f"rtl/{name}.sv  {len(prog)} 个门，{512 if both else 256} 种输入全对")
        return 0
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main())
