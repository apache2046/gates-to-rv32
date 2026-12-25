"""同一个函数的几种写法各要几个门：照代码直接搭是多少，交给综合器化简之后又是多少。

    python3 gatecount.py maj3 maj3.sv alt/maj3_min.sv …        第一个参数是模块名

做法是让 Yosys 综合两遍：第一遍加 -noabc，不许它重新组织逻辑；第二遍正常综合。最后比较几份网表是不是同一个电路。
晶体管数用的是 Yosys 自带的估算（stat -tech cmos）：非门 2 个，与非、或非 4 个，与、或 6 个，选择器和异或 12 个。
"""
import re
import subprocess
import sys

NAMES = {"$_NOT_": "非", "$_AND_": "与", "$_OR_": "或", "$_NAND_": "与非", "$_NOR_": "或非", "$_XOR_": "异或", "$_XNOR_": "同或", "$_MUX_": "选择器",
         "$_ANDNOT_": "与（一个输入取反）", "$_ORNOT_": "或（一个输入取反）"}


def synth(path: str, top: str, extra: str = "") -> tuple[dict[str, int], str, str]:
    """返回 {门的名字: 个数}、估算的晶体管数、网表的文字。"""
    cmd = (f"read_verilog -sv {path}; synth -top {top} {extra}; tee -o build/gatecount.txt stat -tech cmos; "
           "write_verilog -noattr -noexpr build/gatecount.v")
    r = subprocess.run(["yosys", "-q", "-p", cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode:
        sys.exit(r.stdout)
    out = open("build/gatecount.txt", encoding="utf-8").read()
    cells = {NAMES.get(c, c): int(n) for n, c in re.findall(r"^\s+(\d+)\s+(\$_\w+_)\s*$", out, re.M)}
    return cells, re.search(r"transistors:\s+(\d+)", out).group(1), open("build/gatecount.v", encoding="utf-8").read()


def wide(s: str, n: int) -> str:
    """补空格到 n 列；一个汉字在终端里占两列。"""
    return s + " " * (n - sum(2 if ord(ch) > 0x2e80 else 1 for ch in s))


def show(cells: dict[str, int], fets: str, _: str) -> str:
    return f"{sum(cells.values())} 个门，{fets} 个晶体管（" + "，".join(f"{k} {v}" for k, v in cells.items()) + "）"


if __name__ == "__main__":
    top, files, nets = sys.argv[1], sys.argv[2:], set()
    for f in files:
        after = synth(f, top)
        nets.add(after[2])
        print(f"{wide(f, 20)}照代码搭：{show(*synth(f, top, '-noabc'))}")
        print(f"{wide('', 20)}化简之后：{show(*after)}")
    print(f"化简之后的 {len(files)} 份网表：" + ("逐字相同" if len(nets) == 1 else f"有 {len(nets)} 种不同的样子"))
