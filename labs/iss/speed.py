"""几个指令集模拟器执行同一个循环，各有多快。

    python3 speed.py build --from sol      （平时用 make speed）

程序：一个有取数、存数、分支和运算的小循环，圈数按各自的快慢选，让每个都跑上一小会儿。
每个跑两次，圈数不同，用时间差除以指令数的差：启动、装载的时间就抵消了。量的是占用处理器的时间，不是墙上的钟。
"""
from __future__ import annotations

import json
import resource
import subprocess
import sys
from pathlib import Path

from check import HERE, ROOT, Build, rvasm, rvsim

sys.path.insert(0, str(ROOT / "tools"))
import rv_sail  # noqa: E402

LOOP = """
        la    a0, buf
        li    a1, {n}
loop:   lw    t0, 0(a0)
        addi  t0, t0, 3
        xor   t1, t0, a1
        srli  t1, t1, 5
        add   t2, t2, t1
        sw    t0, 0(a0)
        andi  t3, a1, 7
        beqz  t3, skip
        addi  t2, t2, 1
skip:   addi  a1, a1, -1
        bnez  a1, loop
stop:   ebreak
        .data
buf:    .word 1
"""
B = Path(sys.argv[1])


def image(n: int, base: int = 0):
    return rvasm.assemble(LOOP.format(n=n), base)


def cpu_time(who) -> float:
    u = resource.getrusage(who)
    return u.ru_utime + u.ru_stime


def inside(run):
    """在这个 Python 进程里运行的模拟器：返回（用时，指令数）。"""
    def go(n):
        words = image(n).words
        t0 = cpu_time(resource.RUSAGE_SELF)
        count = run(words)
        return cpu_time(resource.RUSAGE_SELF) - t0, count
    return go


def mine(words):
    cpu = build.m.Cpu(words)
    return build.m.run(cpu, 10**9)


def theirs(words):
    sim = rvsim.Sim()
    sim.load_words(words)
    return sim.run(10**9)


def calls(run, n: int = 300) -> float:
    """平均执行一条指令，要调用几次 Python 函数。"""
    seen = [0]

    def watch(frame, event, arg):
        seen[0] += event == "call"
    words = image(n).words
    sys.setprofile(watch)
    count = run(words)
    sys.setprofile(None)
    return seen[0] / count


def iss(n):
    f = B / "speed.hex"
    img = image(n)
    f.write_text("".join(f"{w:08x}\n" for w in img.words))
    t0 = cpu_time(resource.RUSAGE_CHILDREN)
    out = subprocess.run([str(ROOT / "iss/build/iss"), "--map", "small", str(f)], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout
    return cpu_time(resource.RUSAGE_CHILDREN) - t0, int(out.split("共执行 ")[1].split()[0])


def sail(n):
    img = image(n, rv_sail.BASE)
    elf, cfg = B / "speed.elf", B / "speed.json"
    rv_sail.write_elf(elf, img.data)
    cfg.write_text(json.dumps(rv_sail.config(1 << 20)))
    t0 = cpu_time(resource.RUSAGE_CHILDREN)
    p = subprocess.run([str(rv_sail.simulator()), "--config", str(cfg), "--stop-at-pc", f"0x{img.symbols['stop']:x}", str(elf)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    used = cpu_time(resource.RUSAGE_CHILDREN) - t0
    if p.returncode:
        sys.exit(f"FAIL  Sail：{p.stdout[-300:]}{p.stderr[-300:]}")
    return used, theirs(image(n).words) - 1                 # 它不报告条数：用 rvsim 数，去掉最后的 ebreak


build = Build(HERE / (sys.argv[sys.argv.index("--from") + 1] if "--from" in sys.argv else "ex"))
RUNS = [("你写的这一个（Python）", inside(mine), 3_000), ("tools/rvsim.py（Python）", inside(theirs), 3_000)]
CALLS = [calls(mine), calls(theirs)]
if rv_sail.simulator():
    RUNS.append(("Sail 官方模型（由规范生成的 C++）", sail, 800))
if (ROOT / "iss/build/iss").exists():
    RUNS.append(("iss/（手写的 C++）", iss, 2_000_000))
else:
    print("没有编译 C++ 版：先运行 make -C ../../iss")
rows = []
for name, go, n in RUNS:
    (t1, k1), (t2, k2) = go(n), go(4 * n)
    rows.append([name, (k2 - k1) / max(t2 - t1, 1e-6), CALLS[len(rows)] if len(rows) < 2 else None])
if "--json" in sys.argv:
    print(json.dumps(rows, ensure_ascii=False))
else:
    for name, rate, n in rows:
        t = 1e9 / rate
        long = f"{t / 60:3.0f} 分钟" if t > 90 else f"{t:3.0f} 秒  "
        more = f"，每条指令调用 {n:.0f} 次 Python 函数" if n else ""
        print(f"  每秒 {rate / 1e4:6.0f} 万条   10 亿条要 {long}   {name}{more}")
