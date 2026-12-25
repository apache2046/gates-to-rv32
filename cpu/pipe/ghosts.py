#!/usr/bin/env python3
"""作废的指令写了寄存器，写坏的值后来怎么样了（make ghosts 调用，和 BUG=core_pipe__ghost 一起用）。

用法：python3 -B ghosts.py 仿真.vvp 程序.hex … [--list]
看的是处理器自己的流水线记录：WB 段的有效位是 0，却写了寄存器，就是作废的指令在写。
从那时起跟踪这个寄存器，直到：有一条正常的指令读到它；或者正常的指令把它重新写掉；或者程序停机。
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
import rvcover  # noqa: E402
import rvsim  # noqa: E402
from env import tool_env  # noqa: E402

READ, REWRITTEN, NOBODY = "被一条正常的指令读到", "还没有人读到，就被正常的指令重新写掉", "直到停机都没有人碰"


def records(vvp: str, hexf: Path):
    """每个周期一项：ID、EX 段的（有效、pc），WB 段的（有效、rd、值），forwarding 的四个标志。"""
    log = HERE / "build/ghosts.pipe"
    log.unlink(missing_ok=True)
    subprocess.run(["vvp", "-n", vvp, f"+hex={hexf}", f"+pipe={log}", "+max=200000"], cwd=HERE, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True)
    for line in log.read_text(encoding="utf-8").split("\n"):
        t = line.split()
        if t:
            at = {name: t.index(name) for name in ("ID", "EX", "WB", "FW")}
            yield int(t[0]), t[at["ID"] + 1:at["ID"] + 3], t[at["EX"] + 1:at["EX"] + 3], (t[at["WB"] + 1], int(t[at["WB"] + 3].replace("x", "0"), 16), t[at["WB"] + 4]), t[at["FW"] + 1]


def follow(vvp: str, hexf: Path) -> tuple[int, int, dict, list[str]]:
    words, now, spoilt = rvsim.read_hex(hexf), {}, {}          # now：寄存器本来应有的值；spoilt：现在被写坏的寄存器
    writes = changed = 0
    end, notes = dict.fromkeys((READ, REWRITTEN, NOBODY), 0), []
    recs = list(records(vvp, hexf))
    for k, (cycle, in_id, _, (valid, rd, value), _) in enumerate(recs):
        if rd and valid == "1":
            now[rd] = value
            if spoilt.pop(rd, None):
                end[REWRITTEN] += 1
                notes.append(f"第 {cycle} 个周期：正常的指令写 {rvsim.ABI[rd]} = {value}")
        elif rd:
            writes += 1
            if now.get(rd) != value:
                changed += 1
                notes.append(f"第 {cycle} 个周期：作废的指令把 {rvsim.ABI[rd]} 从 {now.get(rd, '没写过')} 改成 {value}")
                spoilt[rd] = True
        if k + 1 == len(recs) or in_id[0] != "1" or recs[k + 1][2] != in_id:
            continue
        # 这个周期在 ID 读寄存器、下个周期进 EX 的那条。寄存器堆先写后读，所以上面的写它已经看得到
        insn, fw = rvsim.decode(words[int(in_id[1], 16) // 4]), recs[k + 1][4]
        for field, flags in (("rs1", fw[:2]), ("rs2", fw[2:])):
            if insn and field in rvcover.READS.get(rvsim.INSNS[insn.name][0], ()) and flags == "00" and spoilt.pop(getattr(insn, field), None):
                end[READ] += 1
                notes.append(f"第 {cycle} 个周期：pc = {in_id[1]} 的指令读到了写坏的 {rvsim.ABI[getattr(insn, field)]}")
    end[NOBODY] += len(spoilt)
    return writes, changed, end, notes


vvp, *files = [a for a in sys.argv[1:] if a != "--list"]
total, times, ends = 0, 0, dict.fromkeys((READ, REWRITTEN, NOBODY), 0)
for f in map(Path, files):
    w, c, e, lines = follow(vvp, f)
    total, times = total + w, times + c
    ends = {k: n + e[k] for k, n in ends.items()}
    if "--list" in sys.argv:
        print("\n".join(lines))
print(f"{len(files)} 个程序：作废的指令写了 {total} 次寄存器，{times} 次改变了里面的值。后来：")
for k, n in ends.items():
    print(f"{n:>7} 次  {k}")
