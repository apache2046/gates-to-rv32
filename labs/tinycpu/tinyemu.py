"""tinycpu 的标准答案：用软件照着 isa.txt 的最后一列，一条一条地做。

    python3 tinyemu.py build/sum.hex                    打印每一条做了什么（和纸上那张表一样）
    python3 tinyemu.py build/sum.hex build/sum.trace    和处理器仿真时留下的记录逐条对照
"""
import sys

from tinyasm import load_isa


class Unset(Exception):
    """读了一个还没有赋过值的寄存器"""


def get(r, i):
    if r[i] is None:
        raise Unset(f"r{i}")
    return r[i]


def step(pc, r, insn):
    """执行一条：r 是四个寄存器，直接在上面改；返回（下一个 PC，送出的数，没有送就是 None）"""
    op, d, a, b = insn >> 6, insn >> 4 & 3, insn >> 2 & 3, insn & 3
    nxt, out = (pc + 1) % 16, None
    if op == 0:                                 # set rd, imm
        r[d] = insn & 15
    elif op == 1:                               # add rd, ra, rb
        r[d] = (get(r, a) + get(r, b)) % 256
    elif op == 2:                               # out rb
        out = get(r, b)
    elif get(r, b) != get(r, 0):                # jne rb, target
        nxt = insn >> 2 & 15
    return nxt, out


def run(rom, limit=1000):
    """从 PC = 0 开始，每执行一条给出（pc，四个寄存器，下一个 pc，送出的数）。跳到自己，或者到了上限，就停"""
    pc, r = 0, [None] * 4
    for _ in range(limit):
        try:
            nxt, out = step(pc, r, rom[pc])
        except Unset as e:
            e.pc = pc
            raise
        yield pc, list(r), nxt, out
        if nxt == pc:
            return
        pc = nxt


def decode(insn, isa):
    """机器码 → 汇编：找出固定的 0 和 1 都对得上的那一行，再把字母位置上的数取出来"""
    bits = f"{insn:08b}"
    for name, (args, form) in isa.items():
        form = form.replace(" ", "")
        if all(f == b for f, b in zip(form, bits) if f in "01"):
            ops = []
            for arg in args:
                letter = arg[1] if arg[0] == "r" else arg[0]
                v = int("".join(b for f, b in zip(form, bits) if f == letter), 2)
                ops.append(f"r{v}" if arg[0] == "r" else str(v))
            return f"{name} {', '.join(ops)}"
    return f"（不认识 {bits}）"


def show(v):
    return "x" if v is None else str(v)


def compare(rom, records, isa):
    """records 的每一行是处理器执行一条之后的样子：pc r0 r1 r2 r3 下一个pc 送出的数（没有送就是 -）"""
    n, outs = 0, []
    try:
        for (pc, r, nxt, out), rec in zip(run(rom, len(records)), records):
            want = [show(pc), *map(show, r), show(nxt), "-" if out is None else str(out)]
            got = rec.split()
            if got != want:
                print((f"前 {n} 条一样，第 {n + 1} 条不一样" if n else "第 1 条就不一样") + f"：PC = {pc}，{decode(rom[pc], isa)}")
                for name, g, w in zip(["PC", "r0", "r1", "r2", "r3", "下一个 PC", "送出的数"], got, want):
                    if g != w:
                        print(f"  {name}：标准答案是 {w}，处理器给出 {g}")
                print("FAIL  同一条指令，处理器和标准答案做得不一样：先查硬件")
                return 1
            n += 1
            outs += [str(out)] if out is not None else []
    except Unset as e:
        print(f"前 {n} 条一样，第 {n + 1} 条是 PC = {e.pc} 的 {decode(rom[e.pc], isa)}，它要读 {e}，可是还没有给 {e} 赋过值")
        print("FAIL  标准答案也做不下去：先查程序")
        return 1
    print(f"PASS  {n} 条指令，每一条都和标准答案一样。送出的数：{' '.join(outs) or '没有'}")
    return 0


def main():
    isa = load_isa()
    rom = [int(t, 16) for t in open(sys.argv[1]).read().split()]
    if len(sys.argv) > 2:
        sys.exit(compare(rom, open(sys.argv[2]).read().split("\n")[:-1], isa))
    print("第几条  PC  指令               r0   r1   r2   r3  下一个 PC  送出")
    try:
        for n, (pc, r, nxt, out) in enumerate(run(rom), 1):
            print(f"{n:4}  {pc:4}  {decode(rom[pc], isa):<16}" + "".join(f"{show(v):>5}" for v in r) + f"{nxt:8}" + ("" if out is None else f"{out:8}"))
    except Unset as e:
        sys.exit(f"停在 PC = {e.pc} 的 {decode(rom[e.pc], isa)}：它要读 {e}，可是还没有给 {e} 赋过值")


if __name__ == "__main__":
    main()
