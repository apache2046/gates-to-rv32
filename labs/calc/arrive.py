"""设计内部的一组线，每一位要等几级才算出来，后面到输出还有几级。用来看长路是怎样首尾相接的。

    python3 arrive.py 顶层模块 线的名字 文件 文件 …          线的名字带上例化的名字，例如 u_arith.mag

和 size.py 一样映射到 iCE40：一个查找表、一个进位单元都算一级。
"""
import json
import subprocess
import sys
import tempfile
from functools import cache
from pathlib import Path

top, wire, files = sys.argv[1], sys.argv[2], " ".join(sys.argv[3:])
sys.setrecursionlimit(20000)
with tempfile.TemporaryDirectory() as tmp:
    net = Path(tmp) / "net.json"
    r = subprocess.run(["yosys", "-q", "-p", f"read_verilog -sv {files}; synth_ice40 -top {top} -noflatten; flatten; write_json {net}"],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode:
        sys.exit(r.stdout[-800:])
    m = json.loads(net.read_text())["modules"][top]
if wire not in m["netnames"]:
    known = [n for n in m["netnames"] if n.count(".") < 2 and not any(x in n for x in ("$", "[", "SB_"))]
    sys.exit(f"设计里没有 {wire} 这组线。有这些：" + "、".join(known))

before, after = {}, {}                                  # 每根线由哪些线算出来，又被拿去算哪些线
for c in m["cells"].values():
    if c["type"] in ("SB_LUT4", "SB_CARRY"):
        pins = {d: [b for p, bits in c["connections"].items() if c["port_directions"][p] == d for b in bits if isinstance(b, int)]
                for d in ("input", "output")}
        for y in pins["output"]:
            before[y] = pins["input"]
        for x in pins["input"]:
            after.setdefault(x, []).extend(pins["output"])


@cache
def arrive(b: int) -> int:
    """从输入到这根线，最长要穿过几级。"""
    return 1 + max(map(arrive, before[b]), default=0) if b in before else 0


@cache
def remain(b: int) -> int:
    """从这根线到输出，最长还要穿过几级。"""
    return max((1 + remain(y) for y in after.get(b, [])), default=0)


print(f"  {wire}   几级以后到   后面还有几级   合计")
for i, b in reversed(list(enumerate(m["netnames"][wire]["bits"]))):
    if isinstance(b, int):
        print(f"  第 {i:2d} 位 {arrive(b):12d} {remain(b):14d} {arrive(b) + remain(b):10d}")
