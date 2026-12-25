"""看一眼 Verilator 生成的 C++：只留下给信号赋值的那几句，把又长又绕的名字改短。

    python3 -B vcode.py mux count

改名的规则：去掉模块前缀和类型转换，0x0000000fU 写成 15，暂存新值的变量叫 xxx_new。
一句赋值要是紧接着又被下一句盖掉，就不印。除此之外，次序和内容都是 Verilator 写的。
"""
import re
import sys
from pathlib import Path

from lab import must

# 每个文件看哪几个信号（时钟和激励不看），加什么选项。没有人读的信号会被整个删掉；
# count.sv 的 prev、sum 只有波形要用，所以打开记波形的选项，才看得见它们
SHOW = {"mux": (["ns", "p", "q", "y"], []), "count": (["q_new", "q", "prev", "sum"], ["--trace-vcd"])}


def tidy(text):
    text = re.sub(r"//.*", "", text)
    text = " ".join(text.split())
    text = re.sub(r"\w*__Vdly__tb_\w+?__DOT__(\w+?)(_0)?\b", r"\1_new", text)
    text = re.sub(r"(vlSelfRef\.)?tb_\w+?__DOT__", "", text)
    text = re.sub(r"\(::IData\)\((\w+)\)", r"\1", text)
    return re.sub(r"\b(0x[0-9a-f]+|\d+)U\b", lambda m: str(int(m[1], 0)), text)


for name in sys.argv[1:]:
    signals, flags = SHOW[name]
    folder = Path("build") / f"c_{name}"
    must(["verilator", "--cc", "--timing", *flags, "-Wno-fatal", "-Wno-lint", "--top-module", f"tb_{name}", "-Mdir", str(folder), f"{name}.sv"])
    code = tidy((folder / f"Vtb_{name}___024root__0.cpp").read_text())
    found = [re.fullmatch(r"(\w+) = (.+)", s.strip()) for s in re.split("[;{}]", code)]
    lines = [m.groups() for m in found if m and m[1] in signals]
    print(f"{name}.sv 变成了：")
    for i, (left, right) in enumerate(lines):
        if i + 1 == len(lines) or lines[i + 1][0] != left:
            print(f"    {left} = {right};")
