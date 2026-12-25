#!/usr/bin/env python3
"""检查练习 stalecheck：先是手写的几小段，再是固件，最后是没有修过的内核。    t_stalecheck.py ex|sol"""
import importlib.util
import subprocess
import sys
from collections import namedtuple
from pathlib import Path

Step = namedtuple("Step", "pc insn store")
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
from env import iss_bin  # noqa: E402

ISS = str(iss_bin())
spec = importlib.util.spec_from_file_location("stalecheck", Path(sys.argv[1]) / "stalecheck.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

NOP, C_NOP, FENCE_I, FENCE = 0x00000013, 0x0001, 0x0000100F, 0x0FF0000F


def s(pc, insn=NOP, store=None):
    return Step(pc, insn, store)


SMALL = [
    ("没有写过内存", [s(0x100), s(0x104), s(0x108)], []),
    ("写了数据，没有执行它", [s(0x100, store=(0x200, 4)), s(0x104), s(0x108)], []),
    ("改了后面的一条，直接执行", [s(0x100, store=(0x108, 4)), s(0x104), s(0x108)], [2]),
    ("改完有 fence.i", [s(0x100, store=(0x108, 4)), s(0x104, FENCE_I), s(0x108)], []),
    ("只有 fence，没有 fence.i", [s(0x100, store=(0x108, 4)), s(0x104, FENCE), s(0x108)], [2]),
    ("fence.i 在改之前", [s(0x100, FENCE_I), s(0x104, store=(0x108, 4)), s(0x108)], [2]),
    ("只改了一个字节", [s(0x100, store=(0x107, 1)), s(0x104), s(0x108)], [1]),
    ("改的是旁边的两个字节", [s(0x100, store=(0x106, 2)), s(0x104, C_NOP), s(0x108)], []),
    ("指令跨在两个字上", [s(0x100, C_NOP, store=(0x104, 2)), s(0x102, NOP), s(0x106, C_NOP)], [1]),
    ("一条指令改写自己", [s(0x100, store=(0x100, 4)), s(0x104), s(0x100)], [2]),
    ("同一处执行两次", [s(0x100, store=(0x104, 4)), s(0x104), s(0x104), s(0x108, FENCE_I), s(0x104)], [1, 2]),
]


def trace(image: str, count: int) -> list[Step]:
    """在指令集模拟器上跑 count 条指令，每条变成一个 Step"""
    out = Path("build/stalecheck.trace")
    subprocess.run([ISS, "--ram", "64M", "--quiet", "--max", str(count), "--lines", str(out), image], stdout=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    steps = []
    with open(out, encoding="ascii") as f:
        for line in f:
            pc, insn, _, _, at, mask, *_ = line.split()
            steps.append(Step(int(pc, 16), int(insn, 16), (int(at, 16), {"1": 1, "3": 2, "f": 4}[mask]) if mask != "0" else None))
    out.unlink()
    return steps


bad = 0


def judge(name: str, steps: list[Step], want: list[int]) -> None:
    global bad
    try:
        got = module.find_stale(steps)
    except Exception as e:  # noqa: BLE001
        got = f"{type(e).__name__}：{e}"
    if got == want:
        print(f"ok    {name}")
    else:
        bad += 1
        print(f"FAIL  {name}：应当是 {want}，得到 {got if len(str(got)) < 80 else str(got)[:77] + '…'}")


for case in SMALL:
    judge(*case)
fw = trace("build/linux.elf", 60)
judge("固件：还回 8 个字节以后有 fence.i", fw, [])
fw = trace("build/plain.elf", 60)
judge("固件：去掉 fence.i", fw, [k for k, t in enumerate(fw) if t.pc == 0x80000000][1:])
for image, what in (("build/near_fixed.bin", "修好的内核，第一个信号前后的 20 万条指令"), ("build/near_raw.bin", "没有修过的内核，同样的一段")):
    steps = trace(image, 200_000)
    call = [k for k, t in enumerate(steps) if t.insn == 0x08B00893 and t.pc >= 0x80380000]       # 用户栈上的 li a7, 139
    judge(what, steps, sorted(call + [k + 1 for k in call]) if "raw" in image else [])
    if "raw" in image and not bad:
        k = call[0]
        print(f"      找到了：第 {k} 条和第 {k + 1} 条，0x{steps[k].pc:08x} 处的 li a7, 139 和紧跟着的 ecall")
if bad:
    print(f"FAIL  stalecheck：{bad} 项不对")
    sys.exit(1)
print("PASS  stalecheck")
