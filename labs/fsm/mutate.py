#!/usr/bin/env python3
"""给测试台打分：把一份好的设计改坏很多次，每次只改一处，看测试台抓得住几处。

    python3 mutate.py uart_tx.sv uart_tx.mut sim-uart_tx hard-uart_tx

第一个参数是设计，第二个是改动清单，后面是要打分的 make 目标（一个或几个）。
清单里每行一处改动，写成“说明 :: 原文 => 改成”；原文必须在设计里恰好出现一次。# 开头的行是注释。
改坏的文件写在 build/mut/ 里，不碰原来的设计。先跑一遍没有改过的设计：它必须通过，否则打分没有意义。
"""
import os
import signal
import subprocess
import sys
from pathlib import Path

LIMIT = 60          # 秒。改坏的设计可能让仿真停不下来，到时间就算测试台没有放行


def run(target: str, dut: str) -> bool:
    """运行一个 make 目标，返回测试台有没有放行。"""
    p = subprocess.Popen(["make", "-s", target, f"DUT={dut}"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, start_new_session=True)
    try:
        out, _ = p.communicate(timeout=LIMIT)
        return p.returncode == 0 and b"PASS" in out
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)            # 连同 make 启动的仿真器一起停掉
        p.communicate()
        return False


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    design, listing, targets = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
    text = design.read_text(encoding="utf-8")
    out = Path("build/mut")
    out.mkdir(parents=True, exist_ok=True)
    for t in targets:
        if not run(t, str(design)):
            print(f"FAIL  {t}：没有改过的 {design} 都通不过，先把它修好")
            return 1
    print(f"没有改过的 {design}：" + "，".join(f"{t} 放行" for t in targets) + "。下面每次只改坏一处：")
    score, total = dict.fromkeys(targets, 0), 0
    for line in listing.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        what, _, change = line.partition(" :: ")
        old, _, new = change.partition(" => ")
        old, new = old.strip(), new.strip()
        if text.count(old) != 1:
            print(f"FAIL  “{what}”：原文 {old!r} 在 {design} 里出现了 {text.count(old)} 次，应当恰好一次")
            return 1
        total += 1
        bad = out / f"{design.stem}_{total:02d}.sv"
        bad.write_text(text.replace(old, new), encoding="utf-8")
        marks = []
        for t in targets:
            caught = not run(t, str(bad))
            score[t] += caught
            marks.append("抓住" if caught else "漏掉")
        print(f"  {'  '.join(marks)}  {what.strip()}", flush=True)
    for t in targets:
        print(f"{t}：{total} 处改坏，抓住 {score[t]} 处")
    return 0


if __name__ == "__main__":
    sys.exit(main())
