#!/usr/bin/env python3
"""由参考答案生成改坏的版本：python3 -B bugs/make.py（在 cpu/zbb 里运行；--check 只核对）。
每一个只改一处，都是加指令时真的会犯的错。文件名 __ 前面是它顶替的模块。"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOL = HERE.parent / "sol/rtl"
BUGS = {
    # 名字: (原文, 改成)
    "decoder__pack": ("ctrl.illegal  = !(funct3 == 3'b100 && field2 == 5'd0);",
                      "ctrl.illegal  = (funct3 != 3'b100);"),
    "decoder__rori": ("                        7'b0110000: ctrl.alu_op = alu_pkg::ALU_ROR;    // rori：移位量在立即数的低 5 位",
                      "                        7'b0110000, 7'b0110001: ctrl.alu_op = alu_pkg::ALU_ROR;    // rori"),
    "decoder__uses2": ("                    7'b0110000: begin\n                        case (funct3)\n                            3'b001:  ctrl.alu_op  = alu_pkg::ALU_ROL;",
                       "                    7'b0110000: begin\n                        ctrl.uses_rs2 = 1'b0;\n                        case (funct3)\n                            3'b001:  ctrl.alu_op  = alu_pkg::ALU_ROL;"),
    "decoder__idle2": ("                        ctrl.uses_rs2 = 1'b0;\n                        ctrl.illegal  = !(funct3 == 3'b100 && field2 == 5'd0);",
                       "                        ctrl.illegal  = !(funct3 == 3'b100 && field2 == 5'd0);"),
    "alu__clz0": ("        clz  = 6'd32;                                   // 全是 0 时的答案", "        clz  = 6'd0;"),
    "alu__cpop5": ("            alu_pkg::ALU_CPOP:                    y = {26'b0, cpop};", "            alu_pkg::ALU_CPOP:                    y = {27'b0, cpop[4:0]};"),
    "alu__minsign": ("    assign less = (sgn && a[31] != b[31]) ? a[31]       // 有符号、两数异号：负的那个小\n"
                     "                                          : ~sum[32];   // 其余：没有进位 = 不够减 = a 小",
                     "    assign less = sgn ? sum[31] : ~sum[32];"),
    "alu__orcb": ("{8{|a[31:24]}}", "{8{a[31]}}"),
}

# 做了一半的处理器：前 9 条做了，其中两条有错。用来看裁判的成绩单长什么样（make ex-rtl RTLDIR=bugs/half）
HALF = {
    "alu_pkg.sv": [],
    "rv_pkg.sv": [],
    "alu.sv": [BUGS["alu__clz0"]],
    "decoder.sv": [
        BUGS["decoder__pack"],
        ("                            3'b001:  ctrl.alu_op  = alu_pkg::ALU_ROL;\n                            3'b101:  ctrl.alu_op  = alu_pkg::ALU_ROR;\n", ""),
        ("                            5'd1:    ctrl.alu_op  = alu_pkg::ALU_CTZ;\n                            5'd2:    ctrl.alu_op  = alu_pkg::ALU_CPOP;\n"
         "                            5'd4:    ctrl.alu_op  = alu_pkg::ALU_SEXTB;\n                            5'd5:    ctrl.alu_op  = alu_pkg::ALU_SEXTH;\n", ""),
        ("                        7'b0110000: ctrl.alu_op = alu_pkg::ALU_ROR;    // rori：移位量在立即数的低 5 位\n"
         "                        7'b0010100: begin ctrl.alu_op = alu_pkg::ALU_ORCB; ctrl.illegal = (field2 != 5'd7);  end\n"
         "                        7'b0110100: begin ctrl.alu_op = alu_pkg::ALU_REV8; ctrl.illegal = (field2 != 5'd24); end\n", ""),
    ],
}


def main() -> int:
    stale = []
    (HERE / "half").mkdir(exist_ok=True)
    for name, edits in HALF.items():
        text = (SOL / name).read_text(encoding="utf-8")
        for a, b in edits:
            if text.count(a) != 1:
                sys.exit(f"half/{name}：要改的那一段出现了 {text.count(a)} 次：{a[:50]!r}")
            text = text.replace(a, b)
        out = HERE / "half" / name
        if "--check" in sys.argv:
            stale += [f"half/{name}"] if not out.exists() or out.read_text(encoding="utf-8") != text else []
        else:
            out.write_text(text, encoding="utf-8")
    for name, (a, b) in BUGS.items():
        text = (SOL / (name.split("__")[0] + ".sv")).read_text(encoding="utf-8")
        if text.count(a) != 1:
            sys.exit(f"{name}：要改的那一段出现了 {text.count(a)} 次")
        out, new = HERE / f"{name}.sv", text.replace(a, b)
        if "--check" in sys.argv:
            stale += [name] if not out.exists() or out.read_text(encoding="utf-8") != new else []
        else:
            out.write_text(new, encoding="utf-8")
    print(f"FAIL  过时了，重新运行 bugs/make.py：{' '.join(stale)}" if stale else f"PASS  {len(BUGS)} 个改坏的版本")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
