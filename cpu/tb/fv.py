#!/usr/bin/env python3
"""为处理器的形式验证环境生成一份 SymbiYosys 配置并运行（make fv 调用；在处理器自己的目录里运行）。

用法：python3 ../tb/fv.py --files "a.sv b.sv …" --defs "-DCORE=core_single …" --name fv_core_single [--mode bmc] [--depth 6]
--env 文件  换一个验证环境（默认是旁边的 fv_core.sv）；顶层模块的名字要和文件名相同，规范 rv_spec.sv 总是一起编译。
配置写到 build/<name>.sby，结果在 build/<name>/。默认只打印结论，--full 打印 sby 的全部输出。
"""
from __future__ import annotations

import argparse
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from env import tool_env  # noqa: E402

HERE = Path(__file__).resolve().parent
TEMPLATE = """[options]
mode {mode}
depth {depth}

[engines]
{engine}

[script]
read_verilog -formal -sv {defs} {names}
prep -top {top}

[files]
{files}
"""


def where(text: str, env: Path) -> str:
    """'fv_core.sv:102.13-105.40' → 第 102 行的标号，例如 a_next_pc。"""
    m = re.search(rf"{re.escape(env.name)}:(\d+)", text)
    if not m:
        return ""
    line = env.read_text(encoding="utf-8").split("\n")[int(m.group(1)) - 1]
    label = re.match(r"\s*(\w+):\s*(assert|cover|assume)", line)
    return label.group(1) if label else ""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--files", required=True)
    ap.add_argument("--defs", default="")
    ap.add_argument("--name", required=True)
    ap.add_argument("--env", type=Path, default=HERE / "fv_core.sv")
    ap.add_argument("--mode", default="bmc", choices=["bmc", "prove", "cover"])
    ap.add_argument("--depth", type=int, default=6)
    ap.add_argument("--engine", default="smtbmc yices")
    ap.add_argument("--full", action="store_true")
    a = ap.parse_args(argv)

    files = a.files.split() + [str(HERE / "rv_spec.sv"), str(a.env)]
    build = Path("build")
    build.mkdir(exist_ok=True)
    sby = build / f"{a.name}.sby"
    sby.write_text(TEMPLATE.format(mode=a.mode, depth=a.depth, engine=a.engine, defs=" ".join(shlex.split(a.defs)), top=a.env.stem,
                                   names=" ".join(Path(f).name for f in files), files="\n".join(files)), encoding="utf-8")
    t0 = time.time()
    run = subprocess.run(["sby", "-f", "-d", str(build / a.name), str(sby)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, env=tool_env(), stdin=subprocess.DEVNULL)
    out, secs = run.stdout, time.time() - t0
    if a.full:
        print(out, end="")
    if run.returncode == 0:
        reached = sorted(set(re.findall(rf"reached cover statement {a.env.stem}\.(\w+) at", out)))
        if a.mode == "cover" and not reached:
            print(f"FAIL  形式验证 {a.name}：一条 cover 都没有，这次运行什么也没有说明")
            return 1
        what = {"bmc": f"从复位开始的 {a.depth} 个周期之内，没有任何输入能违反这些断言",
                "prove": "归纳成立：不管运行多久都不会违反这些断言",
                "cover": f"{len(reached)} 条 cover 都走得到：{'、'.join(reached)}"}[a.mode]
        print(f"PASS  形式验证 {a.name}：{what}（{secs:.0f} s）")
        return 0
    labels = []
    for line in out.split("\n"):
        if re.search(r"Assert failed|failed assertion|Unreached cover|unreached cover", line) and where(line, a.env) not in labels + [""]:
            labels.append(where(line, a.env))
    if labels:
        verb = "走不到的 cover" if a.mode == "cover" else "被违反的断言"
        print(f"FAIL  形式验证 {a.name}：{verb} {'、'.join(labels)}（{secs:.0f} s）")
        trace = sorted((build / a.name).glob("engine_*/trace*.vcd"))
        if trace and a.mode != "cover":
            print(f"      反例的波形：{trace[0]}")
    else:
        print(f"FAIL  形式验证 {a.name}：没有得出结论，下面是 sby 的输出（{secs:.0f} s）")
        print("\n".join(out.rstrip().split("\n")[-25:]))
    return 1


if __name__ == "__main__":
    sys.exit(main())
