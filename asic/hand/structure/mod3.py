"""x % 3，x 有 32 位：四种看法，四份 RTL。

    python3 mod3.py rtl         写出 rtl/mod3_*.sv

    percent    直接写 x % 3。工具照“竖式除法”展开：从高位到低位，一位一位地试商
    digits     4 ≡ 1 (mod 3)，所以把 x 看成 16 个四进制数字，加起来余数不变：数字相加，和再拆成数字，再加
    tree       两个 0 – 2 的余数合成一个，搭成树
    signed     同一棵树，换两个约定：余数 0 有两种写法（00 和 11）；每过一层，允许结果差一个负号

另外还有直接用标准单元搭的几棵树（hand），和把 2 的 32 次方种输入全部试一遍的检查（all_inputs，几秒）。
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import cellnet as C  # noqa: E402
import pdks  # noqa: E402

HEAD = "module mod3 (\n    input  logic [31:0] x,\n    output logic [1:0]  r\n);\n"


def percent() -> str:
    return "// 余数：直接写百分号\n" + HEAD + "    assign r = 2'(x % 32'd3);\nendmodule\n"


def digits() -> str:
    return """// 余数：四进制的各位数字相加，余数不变。加两轮，最后剩一个 0 – 9 的小数
""" + HEAD + """    logic [5:0] s;                         // 16 个数字，每个最大 3，和最大 48
    logic [3:0] t;                         // 再把 s 的三个数字加起来，最大 9
    always_comb begin
        s = '0;
        for (int i = 0; i < 16; i++) s = s + {4'b0, x[2*i +: 2]};
        t = {2'b0, s[5:4]} + {2'b0, s[3:2]} + {2'b0, s[1:0]};
        case (t)
            4'd0, 4'd3, 4'd6, 4'd9: r = 2'd0;
            4'd1, 4'd4, 4'd7:       r = 2'd1;
            4'd2, 4'd5, 4'd8:       r = 2'd2;
            default:                r = 'x;
        endcase
    end
endmodule
"""


def tree() -> str:
    return """// 余数：两个余数合成一个，四层的树
""" + HEAD + """    // 0、1、2 三种值；a + b 超过 2 就减 3
    function automatic logic [1:0] add(input logic [1:0] a, input logic [1:0] b);
        case ({a, b})
            4'b00_00, 4'b01_10, 4'b10_01: add = 2'd0;
            4'b00_01, 4'b01_00, 4'b10_10: add = 2'd1;
            4'b00_10, 4'b10_00, 4'b01_01: add = 2'd2;
            default:                      add = 'x;      // 3 不会出现
        endcase
    endfunction
    logic [1:0] n [31];                    // n[15] – n[30] 是叶子，n[0] 是根
    always_comb begin
        for (int i = 0; i < 16; i++) n[15 + i] = (x[2*i +: 2] == 2'd3) ? 2'd0 : x[2*i +: 2];
        for (int i = 14; i >= 0; i--) n[i] = add(n[2*i + 1], n[2*i + 2]);
    end
    assign r = n[0];
endmodule
"""


def signed_tree() -> str:
    return """// 余数：00 和 11 都表示 0。把 2 位全部取反，3 − v ≡ −v (mod 3)，正好是换个符号，所以取反不花门
""" + HEAD + """    // 返回 −(a + b)：两位的加法，进位绕回最低位（4 ≡ 1），再取反
    function automatic logic [1:0] nadd(input logic [1:0] a, input logic [1:0] b);
        logic [2:0] s;
        s    = {1'b0, a} + {1'b0, b};
        nadd = ~(s[1:0] + {1'b0, s[2]});
    endfunction
    logic [1:0] n [31];
    always_comb begin
        for (int i = 0; i < 16; i++) n[15 + i] = x[2*i +: 2];
        for (int i = 14; i >= 0; i--) n[i] = nadd(n[2*i + 1], n[2*i + 2]);
    end
    // 四层，四个负号，抵消了。最后把 11 改回 00
    assign r = (n[0] == 2'b11) ? 2'b00 : n[0];
endmodule
"""


# 两个数字合成一个的那一块：0 可以写成 00，也可以写成 11，写成哪一种由电路挑。前两种得到 a + b，第三种得到 −(a + b)
def node6(n, a, b):
    k = n.nor2_1(a[1], b[1])
    p = n.a22oi_1(b[1], a[1], k, a[0])
    q = n.a21oi_1(a[0], a[1], p)
    s = n.xor2_1(b[0], q)
    return s, n.a22oi_1(p, n.or2_0(a[0], k), s, q)


def node8(n, a, b):
    k, g = n.nor2_1(b[1], a[1]), n.nand2_1(b[1], a[1])
    p = n.a21oi_1(a[0], k, n.nor2_1(a[0], g))
    q = n.nor2_1(b[0], p)
    return n.a21o_1(p, b[0], q), n.a21oi_1(p, n.o21a_1(a[0], k, g), q)


def neg6(n, a, b):
    g = n.nand2_1(a[0], b[0])
    p = n.o22ai_1(a[1], g, a[0], b[0])
    q = n.o21ai_0(b[0], a[1], p)
    return n.xnor2_1(b[1], q), n.a32oi_1(a[1], q, g, p, n.o21ai_0(b[0], a[1], b[1]))


def full_adders(n, d):
    """两只全加器把三个数字变成两个：权为 4 的进位，除以 3 的余数也是 1，绕回最低位。"""
    while len(d) > 2:
        new = []
        while len(d) >= 3:
            a, b, c = d.pop(0), d.pop(0), d.pop(0)
            two, one = n.fa_1(a[0], b[0], c[0])
            four, more = n.fa_1(a[1], b[1], c[1])
            new += [(one, more), (four, two)]
        d = new + d
    return node6(n, *d)


def hand() -> dict[str, dict]:
    """打磨的起点。"""
    out = {}
    for how in ("fa", node6, node8, neg6):
        n = C.Net("mod3", x=("input", 32), r=("output", 2))
        d = [(n.x[2 * i], n.x[2 * i + 1]) for i in range(16)]
        if how == "fa":
            d = [full_adders(n, d)]
        while len(d) > 1:
            d = [how(n, d[i], d[i + 1]) for i in range(0, len(d), 2)]
        n.r[0], n.r[1] = n.nor2b_1(d[0][1], d[0][0]), n.nor2b_1(d[0][0], d[0][1])           # 把 11 改回 00
        out[how if how == "fa" else how.__name__] = n.module()
    return out


def all_inputs(m: dict, p: int = 3) -> tuple[bool, str]:
    """r 是不是 x % p，2^32 种输入一个不漏：把网表翻译成一段 C++，一次算 64 种，编译了跑。"""
    name, lines, todo = {"0": "0", "1": "~0ull"}, [], dict(m["cells"])
    for i, w in enumerate(m["ports"]["x"]["bits"]):
        name[w] = f"x{i}"
    while todo:
        left = len(todo)
        for k, c in list(todo.items()):
            s = pdks.short_of(C.PDK, c["type"])
            pins = {q: name.get(c["connections"][q][0]) for q in C.INS[s] if q in c["connections"]}
            if None not in pins.values():
                for o in C.INFO[c["type"]]["pins"]:
                    if o["direction"] == "output" and o["name"] in c["connections"]:
                        if o["function"] in ("0", "1"):                      # 常数单元
                            name[c["connections"][o["name"]][0]] = name[o["function"]]
                            continue
                        name[c["connections"][o["name"]][0]] = f"n{len(lines)}"
                        lines.append(f"u n{len(lines)} = {re.sub('[A-Z][A-Z0-9_]*', lambda q: pins[q[0]], o['function']).replace('!', '~')};")
                del todo[k]
        if len(todo) == left:
            return False, "有的线没有人驱动，或者有组合环"
    six = [sum(1 << v for v in range(64) if v >> i & 1) for i in range(6)]
    r = [name[w] for w in m["ports"]["r"]["bits"]]
    text = "\n".join(["#include <cstdio>", "typedef unsigned long long u;", "int main() {", f"    static const u R[{p}][{len(r)}] = {{" + ", ".join("{" + ", ".join(f"{sum(1 << v for v in range(64) if (v + k) % p >> q & 1):#x}ull" for q in range(len(r))) + "}" for k in range(p)) + "};",
                      "    for (u h = 0; h < (1ull << 26); h++) {                 // 高 26 位；低 6 位是一个字里的 64 种", *[f"        const u x{i} = {v:#x}ull;" for i, v in enumerate(six)],
                      *[f"        const u x{i} = -(h >> {i - 6} & 1);" for i in range(6, 32)], *["        const " + x for x in lines],
                      f"        const u *w = R[h * 64 % {p}];", "        u bad = " + " | ".join(f"({x} ^ w[{i}])" for i, x in enumerate(r)) + ";",
                      '        if (bad) { printf("%llu\\n", h * 64 + __builtin_ctzll(bad)); return 1; }', "    }", "}"]) + "\n"
    d = C.ROOT / "asic/hand/build/structure/mod3"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"all_{hashlib.sha256(text.encode()).hexdigest()[:12]}"
    f.with_suffix(".cpp").write_text(text, encoding="utf-8")
    subprocess.run(["c++", "-O2", "-o", str(f), str(f.with_suffix(".cpp"))], check=True)
    p = subprocess.run([str(f)], capture_output=True, text=True)
    f.unlink()
    return (True, "2 的 32 次方种输入全对") if p.returncode == 0 else (False, f"x = {p.stdout.strip()} 时不对")


ALL = {"percent": percent, "digits": digits, "tree": tree, "signed": signed_tree}


def main() -> int:
    if sys.argv[1:] == ["rtl"]:
        (HERE / "rtl").mkdir(exist_ok=True)
        for k, f in ALL.items():
            (HERE / f"rtl/mod3_{k}.sv").write_text(f(), encoding="utf-8")
        return 0
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main())
