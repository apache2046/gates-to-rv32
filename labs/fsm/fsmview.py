#!/usr/bin/env python3
"""问 Yosys：这份代码里有几台状态机，每个状态综合之后用什么编码。

    python3 fsmview.py seq101.sv seq101                  让 Yosys 自己决定编码
    python3 fsmview.py seq101.sv seq101 binary           指定编码：one-hot、binary，或者 none（不许改）

做法：运行 Yosys 的 synth，从日志里挑出 fsm_extract、fsm_recode、fsm_info 三步说的话，再把状态码换回源代码里的名字。
"""
import re
import subprocess
import sys


def enum_names(text: str) -> dict[int, str]:
    """源代码里第一个 enum 的“数值 → 名字”。没有写数值的，从 0 开始依次加 1。"""
    text = re.sub(r"//.*", "", text)
    m = re.search(r"\benum\b[^{]*\{([^}]*)\}", text)
    names, value = {}, 0
    for item in (m.group(1).split(",") if m else []):
        name, _, val = item.partition("=")
        if "'" in val:
            base, digits = val.split("'")[1][0].lower(), val.split("'")[1][1:].strip()
            value = int(digits, {"b": 2, "d": 10, "h": 16}[base])
        elif val.strip():
            value = int(val)
        names[value] = name.strip()
        value += 1
    return names


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    src, top, enc = sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else ""
    ask = f'setattr -set fsm_encoding "{enc}" w:state; ' if enc else ""
    p = subprocess.run(["yosys", "-p", f"read_verilog -sv {src}; {ask}synth -top {top} -flatten; stat"],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    log = p.stdout
    if p.returncode:
        print(log[-800:])
        return 1
    names = enum_names(open(src, encoding="utf-8").read())
    m = re.search(r"Extracting FSM `\\(\S+)' from module", log)
    failed = re.search(r"fsm extraction failed: (.*)", log)
    if failed:
        print(f"Yosys 试着提取状态机，没有成功（{failed.group(1)}）：编码就是代码里写的样子")
    elif not m:
        print("Yosys 没有认出状态机" + ("（命令行要求它不要动）" if enc == "none" else "") + "：编码就是代码里写的样子")
    else:
        recode = log[log.index("Executing FSM_RECODE pass"):log.index("Executing FSM_INFO pass")]
        info = log[log.index("Executing FSM_INFO pass"):]
        maps = re.findall(r"^  ([01]+) -> ([01-]+)$", recode, re.M)
        auto = re.search(r"mapping auto encoding to `([\w-]+)", recode)
        bits = re.search(r"Number of state bits:\s+(\d+)", info).group(1)
        print(f"Yosys 认出一台状态机：状态寄存器 {m.group(1)}，{len(maps) or len(names)} 个状态")
        print(f"编码：{auto.group(1) + '（它自己选的）' if auto else enc + '（命令行指定的）'}，用 {bits} 位")
        print("  状态     代码里   综合后")
        for old, new in sorted(maps or [(format(k, "b").zfill(int(bits)),) * 2 for k in names], key=lambda t: int(t[0], 2)):
            print(f"  {names.get(int(old, 2), '?'):<8} {old:<8} {new.replace('-', '0')}")
    stat = log[log.rindex("Printing statistics"):]
    cells = int(re.search(r"^\s+(\d+) cells", stat, re.M).group(1))
    ffs = sum(int(n) for n in re.findall(r"^\s+(\d+)\s+\$_\w*DFF\w*_\s*$", stat, re.M))
    print(f"整个模块 {cells} 个单元，其中触发器 {ffs} 个")
    return 0


if __name__ == "__main__":
    sys.exit(main())
