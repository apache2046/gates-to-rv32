"""四段 C 程序（c/kernels.c，-O2，RV32IM）执行的指令里，运算、取数、存数、分支、跳转各占多少。

    python3 mix.py build            （平时用 make mix）
"""
import json
import random
import sys
import zlib
from pathlib import Path

from cc import HERE, Program, rvsim

sys.path.insert(0, str(HERE / "sol"))
import stats  # noqa: E402  练习 stats 的参考答案

GROUPS = [("运算", rvsim.REGS + rvsim.IMMS + rvsim.SHIFTS + rvsim.MULDIV + ["lui", "auipc"]), ("取数", rvsim.LOADS), ("存数", rvsim.STORES),
          ("条件分支", rvsim.BRANCHES), ("跳转", ["jal", "jalr"])]
AT = 0x4000
rng = random.Random(3)
numbers = [rng.randrange(-1000, 1000) for _ in range(120)]
text = " ".join("".join(rng.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(rng.randrange(1, 9))) for _ in range(300))
small = [rng.randrange(-50, 50) for _ in range(2 * 12 * 12)]


def words32(v) -> bytes:
    return b"".join((x & 0xFFFF_FFFF).to_bytes(4, "little") for x in v)


def ints(sim, at, n):
    return [rvsim.s32(int.from_bytes(sim.ram[at + 4 * k:at + 4 * k + 4], "little")) for k in range(n)]


product = [sum(small[i * 12 + k] * small[144 + k * 12 + j] for k in range(12)) for i in range(12) for j in range(12)]
RUNS = [("插入排序", "sort", (AT, 120), words32(numbers), lambda a0, sim: ints(sim, AT, 120) == sorted(numbers)),
        ("CRC 校验", "crc", (AT, 400), text[:400].encode(), lambda a0, sim: a0 & 0xFFFF_FFFF == zlib.crc32(text[:400].encode())),
        ("数单词", "words", (AT,), text.encode() + b"\0", lambda a0, sim: a0 == 300),
        ("矩阵乘法", "matmul", (AT + 0x1000, AT, AT + 576, 12), words32(small), lambda a0, sim: ints(sim, AT + 0x1000, 144) == product)]
p = Program(HERE / "c/kernels.c", Path(sys.argv[1]) / "mix", "rv32im", "-O2")
rows = []
for title, name, args, data, right in RUNS:
    s = stats.Stats()
    a0, count, sim = p.call(name, *args, mem={AT: data}, watch=s.on_retire)
    if not right(a0, sim):
        sys.exit(f"FAIL  {name} 的结果不对")
    rows.append({"name": title, "count": count, "shares": [round(s.share(g), 1) for _, g in GROUPS], "forward": s.forward, "backward": s.backward})
if "--json" in sys.argv:
    print(json.dumps(rows, ensure_ascii=False))
    sys.exit()
print("占执行条数的百分比：" + "、".join(n for n, _ in GROUPS) + "；分支跳了的比例：往前、往回")
for r in rows:
    f, b = r["forward"], r["backward"]
    print(f"  {'  '.join(f'{v:5.1f}' for v in r['shares'])}   {f'{100 * f[1] / f[0]:3.0f}%' if f[0] else '  — '}  {f'{100 * b[1] / b[0]:3.0f}%' if b[0] else '  — '}   {r['name']}，{r['count']} 条")
print("PASS  mix：四段程序的结果都核对过")
