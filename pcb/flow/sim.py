#!/usr/bin/env python3
"""把整块板拿去仿真：KiCad 的网表 -> SystemVerilog 的顶层 -> Icarus。不需要 KiCad。

    sim.py count4                             tb/tb_count4.sv + 网表变来的 count4.sv + models/ 里的器件
    sim.py count4 --swap U2.12 U2.13          故意把两只引脚的线接反
    sim.py count4 --without R3                故意漏焊一个器件
    sim.py count4 --cut U2.2                  这一只引脚虚焊：看着焊上了，其实没有通

网表用 build/ 里刚做的那一份；没有，就用 out/ 里现成的。
"""
import subprocess
import sys
from os.path import relpath
from pathlib import Path

from lib import board, kicad, net2sv

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(kicad.FLOW.parents[1] / "tools"))
from env import tool_env  # noqa: E402  课程的工具在哪里，由它说了算


def tool(*cmd) -> tuple[int, str]:
    """在这个目录里运行一条命令；路径都写成相对的，报错时短一点。"""
    line = [relpath(c, HERE) if isinstance(c, Path) else c for c in cmd]
    p = subprocess.run(line, cwd=HERE, env=tool_env(), stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode("utf-8", "replace").rstrip()


def simulate(b, swap=(), without=(), folder: str = "sim", net: Path = None,
             cut=()) -> tuple[int, str]:
    """返回 (退出码, 输出)。net：用哪一份网表，不写就自己找。"""
    top = f"tb_{b.NAME}"
    tb = HERE / "tb" / f"{top}.sv"
    if not tb.exists():
        return 0, f"{b.NAME} 没有测试台 tb/{top}.sv，不仿真"
    have = [f for f in (d / f"{b.NAME}.net" for d in (b.BUILD, b.OUT)) if f.exists()]
    if not net and not have:
        sys.exit(f"还没有网表，先运行 sch.py {b.NAME}")
    net = net or have[0]
    out = b.BUILD / folder
    out.mkdir(parents=True, exist_ok=True)
    sv = out / f"{b.NAME}.sv"
    sv.write_text(net2sv.convert(b, net, swap, without, cut), encoding="utf-8")
    rc, text = tool("iverilog", "-g2012", "-Wall", "-s", top, "-o", out / "tb.vvp",
                    tb, sv, *sorted((HERE / "models").glob("*.sv")))
    if rc == 0:
        rc, more = tool("vvp", "-n", out / "tb.vvp")
        text = f"{text}\n{more}".strip()
    return rc, f"网表 {board.show(net)} -> {board.show(sv)}\n{text}"


def main() -> int:
    ap = board.parser(__doc__)
    ap.add_argument("board")
    ap.add_argument("--swap", nargs=2, action="append", default=[], metavar=("引脚", "引脚"))
    ap.add_argument("--without", action="append", default=[], metavar="位号")
    ap.add_argument("--cut", action="append", default=[], metavar="引脚")
    a = ap.parse_args()
    rc, text = simulate(board.load(a.board), a.swap, a.without, cut=a.cut)
    print(text)
    return rc


if __name__ == "__main__":
    sys.exit(main())
