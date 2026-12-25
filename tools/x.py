#!/usr/bin/env python3
"""在课程的工具环境里运行一条命令。

    python3 tools/x.py yosys -V                          命令后面的参数原样传过去
    python3 tools/x.py -C labs/fsm make sim-seq101        先进入 labs/fsm（相对课程根目录）
    python3 tools/x.py --tail 40 -C cpu make check        只显示最后 40 行
    python3 tools/x.py --grep 'PASS|FAIL' -C cpu make check   只显示匹配的行
    python3 tools/x.py --log build/log.txt make -C cpu/pipe check     完整输出另存一份
    python3 tools/x.py --batch cmds.txt                   逐行运行文件里的命令（# 开头是注释），最后汇总

    python3 tools/x.py --bare -C labs/fsm make check      只给系统自带的 PATH：确认读者在自己的终端里直接敲也能跑

退出码就是命令的退出码。--timeout 秒（默认 3600）。--sh 'cd a && b | c' 交给 /bin/sh 执行一整行。
"""
from __future__ import annotations

import argparse
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import ROOT, bare_env, tool_env  # noqa: E402

BARE = False


def stop(p: subprocess.Popen) -> None:
    """连同它启动的子进程一起停：命令自成一组，信号发给整组，不会留下还在跑的仿真。"""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(p.pid, sig)
        except (ProcessLookupError, PermissionError):       # 全都退出了（macOS 在只剩僵尸进程时报 PermissionError）
            return
        time.sleep(0.5)


def run(cmd, cwd: Path, timeout: int, shell: bool) -> tuple[int, str]:
    try:
        p = subprocess.Popen(cmd, cwd=cwd, env=bare_env() if BARE else tool_env(), shell=shell, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    except FileNotFoundError as e:
        return 127, f"找不到命令：{e.filename}"
    try:
        out, _ = p.communicate(timeout=timeout)
        return p.returncode, out.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        stop(p)
        out, _ = p.communicate()
        return 124, out.decode("utf-8", "replace") + f"\n（超过 {timeout} s，已停止）"
    except KeyboardInterrupt:
        stop(p)
        raise


def show(text: str, a) -> None:
    lines = text.rstrip("\n").split("\n") if text.strip() else []
    if a.grep:
        kept = [t for t in lines if re.search(a.grep, t)]
        kept.append(f"（共 {len(lines)} 行，显示 {len(kept)} 行）")
        lines = kept
    if a.tail and len(lines) > a.tail:
        lines = [f"… 省略前面 {len(lines) - a.tail} 行 …"] + lines[-a.tail:]
    if a.head and len(lines) > a.head:
        lines = lines[:a.head] + [f"… 省略后面 {len(lines) - a.head} 行 …"]
    if lines:
        print("\n".join(lines), flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-C", dest="cwd", default=".", help="工作目录（相对课程根目录）")
    ap.add_argument("--tail", type=int, default=0)
    ap.add_argument("--head", type=int, default=0)
    ap.add_argument("--grep", default="")
    ap.add_argument("--log", default="")
    ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--batch", default="")
    ap.add_argument("--sh", default="")
    ap.add_argument("--time", action="store_true", help="最后打印用时")
    ap.add_argument("--bare", action="store_true", help="像读者的电脑那样，只给系统自带的 PATH")
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    global BARE
    BARE = a.bare
    cwd = (ROOT / a.cwd).resolve()
    t0 = time.time()
    if a.batch:
        worst, table = 0, []
        for line in Path(a.batch).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            t1 = time.time()
            rc, out = run(line, cwd, a.timeout, True)
            print(f"$ {line}   → rc={rc}  {time.time() - t1:.1f}s", flush=True)
            show(out, a)
            table.append((rc, line))
            worst = worst or rc
        print("\n".join(f"{'ok  ' if rc == 0 else 'FAIL'} rc={rc:<4} {line}" for rc, line in table))
        return worst
    if a.sh:
        rc, out = run(a.sh, cwd, a.timeout, True)
    else:
        cmd = a.cmd[1:] if a.cmd[:1] == ["--"] else a.cmd
        if not cmd:
            ap.error("没有给出命令")
        rc, out = run(cmd, cwd, a.timeout, False)
    if a.log:
        p = ROOT / a.log
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(out, encoding="utf-8")
    show(out, a)
    if rc or a.time:
        print(f"[退出码 {rc}，{time.time() - t0:.1f} s]")
    return rc


if __name__ == "__main__":
    sys.exit(main())
