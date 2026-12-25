#!/usr/bin/env python3
"""fails —— 连不上、调不动的各种原因，每一种都真的做一次，看屏幕上说什么（make fails）。

    python3 -B fails.py              全部做一遍，每一种打印最要紧的那几行
    python3 -B fails.py tdo0         只做一种，打印 OpenOCD 和 GDB 说的全部话
    python3 -B fails.py --json       给网页用
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import session  # noqa: E402

BUGS = "debug/bugs/"
# 名字，做了什么，设置（和剧本开头的一样；fix 是把 openocd.cfg 里的一处写错），GDB 里敲的命令
CASES: list[tuple[str, str, dict[str, str], str]] = [
    ("nosim", "板子没有上电（仿真没有开）", {"board": "none"}, ""),
    ("tdo0", "TDO 断了，或者芯片里根本没有调试模块", {"sim": "--jtag-fault tdo0"}, ""),
    ("tdo1", "TDO 碰到了电源", {"sim": "--jtag-fault tdo1"}, ""),
    ("swap", "TMS 和 TDI 接反了", {"sim": "--jtag-fault swap"}, ""),
    ("posedge", "tdo 在 tck 的上升沿变，每一位都晚了一位", {"swap": BUGS + "jtag_tap__posedge.sv"}, ""),
    ("irlen", "配置里指令寄存器的位数写错：4，应当是 5", {"fix": "-irlen 5 → -irlen 4"}, ""),
    ("id", "配置里的 IDCODE 不是这颗芯片的", {"fix": "0x10032001 → 0x20032001"}, ""),
    ("reset", "复位键一直按着", {"sim": "--jtag-fault reset"}, ""),
    ("noclk", "芯片的时钟没有起来，JTAG 自己的 tck 是好的", {"swap": BUGS + "jtag_debug__noclk.sv"}, ""),
    ("nohalt", "调试模块要求处理器停下，它不理睬", {"swap": BUGS + "jtag_debug__nohalt.sv"}, ""),
]


def one(name: str, conf: dict[str, str], commands: str) -> dict[str, str]:
    conf = {"elf": "scores", **conf}
    session.BUILD.mkdir(exist_ok=True)
    if "fix" in conf:
        old, new = conf.pop("fix").split(" → ")
        text = (HERE / "openocd.cfg").read_text(encoding="utf-8")
        assert text.count(old) == 1, old
        (session.BUILD / f"{name}.cfg").write_text(text.replace(old, new), encoding="utf-8")
        conf["cfg"] = f"build/{name}.cfg"
    script = session.BUILD / f"{name}.gdb"
    script.write_text("target extended-remote localhost:3333\n" + commands, encoding="utf-8")
    bench = session.Bench(f"fail_{name}", 40)
    ports: dict[str, str] = {}
    try:
        out, _ = session.play(name, script, {k: [v] for k, v in conf.items()}, bench, ports)
    except session.Failed as e:
        out = str(e)
    finally:
        bench.close()
    return {"openocd": session.tidy(bench.said("openocd"), ports), "gdb": session.tidy(out, ports), "board": session.tidy(bench.said("board"), ports)}


def main(argv: list[str]) -> int:
    chosen = [a for a in argv if not a.startswith("-")]
    rows = []
    for name, what, conf, commands in CASES:
        if chosen and name not in chosen:
            continue
        said = one(name, conf, commands)
        lines = [t for t in said["openocd"].splitlines() if re.match(r"(Error|Warn)|.*does not have valid IDCODE", t) and "fence instructions" not in t]
        lines += [t for t in said["gdb"].splitlines()[1:] if t and not t.startswith(("Remote debugging using", "(gdb)"))] if not lines else []
        rows.append({"name": name, "what": what, "said": lines})
        if "--json" not in argv:
            print(f"[{name}] {what}")
            print("\n".join("    " + t for t in ([*said["openocd"].splitlines(), "── GDB ──", *said["gdb"].splitlines()] if chosen else lines[:5] or ["（什么也没有说）"])), flush=True)
    if "--json" in argv:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
