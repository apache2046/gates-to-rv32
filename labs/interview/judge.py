"""手写代码题的第二关：综合一次，看结构合不合要求。由 make ex-… 调用。

  python3 judge.py ram 顶层 块RAM个数 触发器上限 文件…       综合到 iCE40，数块 RAM 和触发器
  python3 judge.py cdc 顶层 [--data 存储名] 文件…            找出每一处跨时钟域的路径，必须都过了两级同步器；
                                                            --data mem：名叫 mem 的存储里的数据可以例外
  python3 judge.py count 顶层 文件…                         几种写法各综合一次，只报数，不判对错
  python3 judge.py synth 顶层 文件…                         能不能变成电路：综合得出来，每根线只有一个驱动，没有组合环
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import cdccheck  # noqa: E402


def yosys(script: str, quiet: bool = False, why: str = "") -> str | None:
    r = subprocess.run(["yosys", *(["-q"] if quiet else []), "-p", script], capture_output=True, text=True)
    if r.returncode:
        print((r.stdout + r.stderr)[-1200:])
        if why:
            print("  " + why)
        print("FAIL  综合没有成功")
        return None
    return r.stdout


def synth(argv: list[str]) -> int:
    top, files = argv[0], " ".join(argv[1:])
    if yosys(f"read_verilog -sv {files}; hierarchy -check -top {top}; proc; check -assert; synth -top {top}; check -assert", quiet=True,
             why="仿真过了，可是它变不成电路：一只触发器只认一种沿，一根线只能有一个驱动，等待和延迟只有仿真器才懂") is None:
        return 1
    print(f"PASS  {top} 能综合")
    return 0


def ram_ff(top: str, files: list[str]) -> tuple[int, int] | None:
    """综合到 iCE40，返回块 RAM 和触发器的个数。"""
    out = yosys(f"read_verilog -sv {' '.join(files)}; synth_ice40 -top {top}")
    if out is None:
        return None
    cells = {k: int(n) for n, k in re.findall(r"^\s+(\d+)\s+(SB_\w+)$", out[out.rfind("==="):], re.M)}
    return sum(n for k, n in cells.items() if k.startswith("SB_RAM40")), sum(n for k, n in cells.items() if k.startswith("SB_DFF"))


def ram(argv: list[str]) -> int:
    top, bram, ff_max = argv[0], int(argv[1]), int(argv[2])
    got = ram_ff(top, argv[3:])
    if got is None:
        return 1
    text = f"{top} 综合到 iCE40：块 RAM {got[0]} 块，触发器 {got[1]} 个"
    if got[0] != bram or got[1] > ff_max:
        print(f"FAIL  {text}。应当是 {bram} 块块 RAM，触发器不超过 {ff_max} 个")
        return 1
    print(f"PASS  {text}")
    return 0


def count(argv: list[str]) -> int:
    for f in argv[1:]:
        got = ram_ff(argv[0], [f])
        if got is None:
            return 1
        print(f"{f:<22} 块 RAM {got[0]} 块，触发器 {got[1]:>2} 个")
    return 0


def cdc(argv: list[str]) -> int:
    top, files = argv[0], argv[1:]
    data = ""
    if "--data" in files:
        k = files.index("--data")
        data = files[k + 1]
        files = files[:k] + files[k + 2:]
    net = Path("build") / f"{top}_cdc.json"
    if yosys(f"read_verilog -sv {' '.join(files)}; hierarchy -top {top}; proc; flatten; setattr -set keep 1 t:$dff t:$adff t:$dffsr; "
             f"synth -top {top}; write_json {net}") is None:
        return 1
    r = subprocess.run([sys.executable, "-B", str(ROOT / "tools" / "cdccheck.py"), str(net), "--top", top], capture_output=True, text=True)
    lines = r.stdout.splitlines()
    good, bad, src = 0, [], ""
    for t in lines:
        s = t.strip()
        if s.startswith("✗ "):
            s = s[2:]
        if s.startswith("已同步"):
            good += 1
        elif re.match(r"(未同步|只有一级|同步器前面有逻辑|使能采样)\s", s):
            src = s.split("→")[0].split(None, 1)[1]
            if not (data and all(x.startswith(data + "[") for x in src.split("、"))):
                bad.append(s)
        elif s.startswith("同步了不止一次"):
            bad.append(s)
    if not lines:
        bad.append((r.stderr or "cdccheck 没有输出")[-300:])
    # 输出引脚后面没有触发器，上面的检查看不到它。一个输出同时取自两个时钟的触发器，用它的那一边就会采到半路上的值
    n, ports = cdccheck.Net(str(net), top, []), {}
    for b, p in n.out_port.items():
        ports.setdefault(p, set()).update(s for s in n.cone(b)[0] if s in n.flops and not (data and n.name[s].startswith(data + "[")))
    for p, srcs in sorted(ports.items()):
        if len({n.dom[s] for s in srcs}) > 1:
            bad.append(f"输出 {p} 直接用了两个时钟的触发器：{'、'.join(sorted({cdccheck.star(n.name[s]) for s in srcs}))}")
    if bad or not good:
        for b in bad or ["没有找到任何一处过了两级同步器的路径"]:
            print("  " + re.sub(r"\s{2,}", "  ", b))
        print(f"FAIL  {top} 的结构检查：上面这几处跨时钟域的路径没有照规矩走")
        return 1
    print(f"PASS  {top} 的结构检查：{good} 处跨时钟域，都直接来自触发器，都过了两级同步器")
    return 0


if __name__ == "__main__":
    modes = {"ram": ram, "cdc": cdc, "count": count, "synth": synth}
    if len(sys.argv) < 4 or sys.argv[1] not in modes:
        sys.exit(__doc__)
    sys.exit(modes[sys.argv[1]](sys.argv[2:]))
