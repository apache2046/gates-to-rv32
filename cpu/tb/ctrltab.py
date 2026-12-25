#!/usr/bin/env python3
"""把 tb_decoder.sv 打印的控制信号排成一张好读的表。

用法：python3 ../tb/ctrltab.py build/kinds.dec          （由 make decode-kinds 调用）
作为模块：rows(path) 返回每条指令的控制信号（字典的列表），给网页上的表和数据通路部件用。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import rvsim  # noqa: E402

A_SEL = ["rs1", "pc", "0"]
B_SEL = ["rs2", "imm"]
WB_SEL = ["alu", "mem", "pc+4"]
ALU_OP = {0: "add", 8: "sub", 1: "sll", 2: "slt", 3: "sltu", 4: "xor", 5: "srl", 13: "sra", 6: "or", 7: "and"}
FIELDS = "reg_we uses_rs1 uses_rs2 a_sel b_sel alu_op wb_sel mem_re mem_we branch jump jalr halt illegal".split()


def rows(path: str | Path) -> list[dict]:
    return parse(Path(path).read_text())


def parse(text: str) -> list[dict]:
    out = []
    for line in text.split("\n"):
        t = line.split()
        if len(t) == len(FIELDS) + 3 and t[0] == "D":
            r = {"word": int(t[1], 16), "imm": rvsim.sx(int(t[-1], 16), 32)}
            r.update((k, int(v)) for k, v in zip(FIELDS, t[2:-1]))
            r["asm"] = rvsim.disasm(r["word"])
            out.append(r)
    return out


def table(items: list[dict]) -> str:
    head = ["机器码", "指令", "reg_we", "a_sel", "b_sel", "alu_op", "wb_sel", "存储器", "改 PC", "立即数"]
    body = []
    for r in items:
        if r["illegal"]:
            body.append([f"{r['word']:08x}", r["asm"], "非法指令"] + [""] * 7)
            continue
        if r["halt"]:
            body.append([f"{r['word']:08x}", r["asm"], "停机"] + [""] * 7)
            continue
        uses_imm = r["b_sel"] == 1
        body.append([
            f"{r['word']:08x}", r["asm"], str(r["reg_we"]), A_SEL[r["a_sel"]], B_SEL[r["b_sel"]], ALU_OP.get(r["alu_op"], "?"),
            WB_SEL[r["wb_sel"]] if r["reg_we"] else "-", "读" if r["mem_re"] else "写" if r["mem_we"] else "-",
            "jalr" if r["jalr"] else "jal" if r["jump"] else "分支" if r["branch"] else "-", str(r["imm"]) if uses_imm else "-"])

    def width(s: str) -> int:
        return sum(2 if ord(c) > 0x2E80 else 1 for c in s)

    cols = [max(width(row[i]) for row in [head] + body) for i in range(len(head))]
    lines = ["  ".join(c + " " * (w - width(c)) for c, w in zip(row, cols)).rstrip() for row in [head] + body]
    return "\n".join(lines)


if __name__ == "__main__":
    print(table(rows(sys.argv[1])))
