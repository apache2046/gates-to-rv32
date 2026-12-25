"""一个文件里的每个模块，综合之后是什么：Yosys 认成哪种元件，放进 iCE40 FPGA 又用了哪些元件。

用法：make cells（看 ffzoo.sv）、make pins（看 ffpins.sv），或者
      python3 -B cells.py [--file=文件.sv] [--ice] [--json] [模块名 …]      --ice 只看 iCE40 那一栏
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
import svcells  # noqa: E402
from env import tool_env  # noqa: E402

# iCE40 触发器的名字是拼出来的：SB_DFF 后面跟着用上的引脚
PINS = {"N": "下降沿", "E": "使能", "SR": "同步复位", "R": "异步复位", "SS": "同步置位", "S": "异步置位"}


def ice40(src: Path, top: str) -> list[tuple[str, int]]:
    """综合到 iCE40，数一数用了哪些元件。"""
    script = f"read_verilog -sv {src.name}; synth_ice40 -top {top}; stat"
    r = subprocess.run(["yosys", "-p", script], cwd=HERE, env=tool_env(), capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        sys.exit(r.stdout[-1500:] + r.stderr[-1500:])
    stat = r.stdout[r.stdout.rindex("Printing statistics"):]
    return [(name, int(n)) for n, name in re.findall(r"^\s+(\d+)\s+(SB_\w+)\s*$", stat, re.M)]


def pins(cell: str) -> str:
    """SB_DFFESR → 使能、同步复位；SB_DFFN → 下降沿"""
    if cell == "SB_LUT4":
        return "查找表"
    m = re.fullmatch(r"SB_DFF(N?)(E?)(SR|R|SS|S|)", cell)
    return "、".join(PINS[p] for p in m.groups() if p) if m else ""


def main(argv: list[str]) -> int:
    src = HERE / next((a.split("=", 1)[1] for a in argv if a.startswith("--file=")), "ffzoo.sv")
    names = [a for a in argv if not a.startswith("--")] or [m for m in svcells.modules(src) if m != "ffzoo"]
    rows = []
    for m in names:
        c = svcells.cells(src, m, [])
        rows.append({"module": m, "word": [{"name": x["name"], "count": x["count"]} for x in c["cells"]],
                     "ice40": [{"name": n, "count": k, "pins": pins(n)} for n, k in ice40(src, m)]})
    if "--json" in argv:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    for r in rows:
        word = "，".join(f"{x['name']} × {x['count']}" for x in r["word"])
        ice = "，".join(x["name"] + (f"（{x['pins']}）" if x["pins"] else "") + f" × {x['count']}" for x in r["ice40"])
        if "--ice" in argv:
            print(f"{r['module']:<11} {ice}")
        else:
            print(f"{r['module']:<8} Yosys：{word}\n{'':<8} iCE40：{ice}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
