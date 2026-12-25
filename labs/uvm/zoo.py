#!/usr/bin/env python3
"""把正确的设计和它的几份错误版本编进同一个模块，运行时用 +dut=名字 选一份。

    python3 -B zoo.py fifo.sv bugs/fifo_*.sv > build/zoo.sv        （Makefile 会替你做）

为什么要这样：UVM 编译一次要十几秒到一两分钟，六个错误版本各编一次太慢。这里每个版本改一个模块名，外面套一个
同名同端口的壳：输入送给每一份，输出只接选中的那一份。
"""
import re
import sys
from pathlib import Path


def main() -> int:
    files = [Path(a) for a in sys.argv[1:]]
    top = files[0].stem
    good = files[0].read_text(encoding="utf-8")
    m = re.search(rf"^module {top} .*?^\);", good, re.S | re.M)
    head = m.group(0)
    params = re.findall(r"^\s*parameter\b[^=\n]*?(\w+)\s*=", head, re.M)          # localparam 由各份自己算，不能从外面给
    ports = re.findall(r"^\s*(input|output)\s+logic\s*(\[[^\]]+\])?\s*(\w+)", head, re.M)
    out = []
    for f in files:
        text = f.read_text(encoding="utf-8")
        out.append(re.sub(rf"^module {top}\b", f"module {top}__{f.stem}", text, count=1, flags=re.M))
    n = len(files)
    out += [f"// 壳：和 {top} 同名同端口", head, "    int    k = 0;", "    string name;", "    initial", '        if ($value$plusargs("dut=%s", name) != 0)',
            "            case (name)"]
    out += [f'                "{f.stem}": k = {i};' for i, f in enumerate(files)]
    out += ['                default: $fatal(1, "FAIL  没有叫 %s 的设计", name);', "            endcase"]
    for d, w, p in ports:
        if d == "output":
            out += [f"    logic {(w or '') + ' ' if w else ''}{p}__v [{n}];", f"    assign {p} = {p}__v[k];"]
    pmap = "#(" + ", ".join(f".{x}({x})" for x in params) + ") " if params else ""
    for i, f in enumerate(files):
        conn = ", ".join(f".{p}({p}__v[{i}])" if d == "output" else f".{p}({p})" for d, _, p in ports)
        out.append(f"    {top}__{f.stem} {pmap}u{i} ({conn});")
    out.append("endmodule")
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
