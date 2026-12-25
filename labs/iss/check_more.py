"""另外三道练习的裁判：指令统计（stats）、从汇编猜回 C（guess）、乘除法（mext）。

    python3 check_more.py stats            检查 ex/stats.py；加 --from sol 检查参考答案；加 --swap 文件 检查另一份
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

import check
from check import HERE, ISA_LAB, SimError, Todo, Wrong, h32, raises, rvasm, rvsim
from lockstep import program

rng = random.Random(7)


# ─────────────────────────────── 指令统计 ───────────────────────────────
TINY = """
        li    a0, 3
back:   addi  a0, a0, -1
        beqz  a0, out             # 往前：跳 1 次
        nop
        j     back
out:    li    a1, 2
again:  addi  a1, a1, -1
        bnez  a1, again           # 往回：跳 1 次
        bltz  a1, back            # 往回：不跳
        ebreak
"""


def expected(words) -> tuple[dict, list, list]:
    """另外算一遍正确答案：先记下全部执行过程，再逐项去数。"""
    log = []
    sim = rvsim.Sim()
    sim.load_words(words)
    sim.run(100_000, log.append)
    names = [rvsim.decode(r.insn) for r in log]
    count = {n: sum(i.name == n for i in names) for n in {i.name for i in names}}
    sides = []
    for back in (False, True):
        jumps = [r.next_pc != r.pc + 4 for r, i in zip(log, names) if i.name in rvsim.BRANCHES and (i.imm < 0) == back]
        sides.append([len(jumps), sum(jumps)])
    return count, sides[0], sides[1]


def collect(m, words):
    s, sim = m.Stats(), rvsim.Sim()
    sim.load_words(words)
    sim.run(100_000, s.on_retire)
    return s


def s_count(m):
    for name in ("sum.s", "fact.s", "hello.s"):
        words = rvasm.assemble((ISA_LAB / name).read_text(encoding="utf-8")).words
        s, want = collect(m, words), expected(words)[0]
        for k in sorted(set(want) | set(s.count)):
            if s.count.get(k, 0) != want.get(k, 0):
                raise Wrong(f"{name} 里 {k} 执行了 {want.get(k, 0)} 次，你数出来 {s.count.get(k, 0)} 次")
    return "sum.s、fact.s、hello.s 都对"


def s_branch(m):
    cases = [("一个小程序", rvasm.assemble(TINY).words)] + [(f"随机程序 {k}", program(k)) for k in range(1, 6)]
    for name, words in cases:
        s, (_, fwd, back) = collect(m, words), expected(words)
        for side, got, want in (("往前", s.forward, fwd), ("往回", s.backward, back)):
            if list(got) != want:
                raise Wrong(f"{name}：{side}的分支执行了 {want[0]} 次，其中跳了 {want[1]} 次；你数出来 {list(got)}" + ("\n程序的文本在 check_more.py 开头的 TINY 里" if name[0] == "一" else ""))
    return "往前、往回的次数和跳的次数都对"


def s_share(m):
    s = m.Stats()
    if s.share(["addi"]) != 0:
        raise Wrong(f"一条都没执行过时，share([\"addi\"]) 应当返回 0，你返回 {s.share(['addi'])!r}")
    s.count = {"addi": 6, "lw": 3, "beq": 1}
    for names, want in ((["addi"], 60), (["lw", "beq"], 40), (["jal"], 0)):
        if abs((s.share(names) or 0) - want) > 1e-9:
            raise Wrong(f"执行了 addi 6 次、lw 3 次、beq 1 次，share({names}) 应为 {want}，你返回 {s.share(names)!r}")


# ─────────────────────────────── 从汇编猜回 C ───────────────────────────────
def same(name: str, cases):
    """同样的参数，原来的汇编和读者的 C 各跑一遍。cases：[(参数, 存储器, 怎样描述这次调用, 从哪里看结果)]"""
    def test(m):
        for args, mem, how, view in cases:
            a, _, s1 = m.old.call(name, *args, mem=mem)
            b, _, s2 = m.new.call(name, *args, mem=mem, limit=20_000)
            if view:
                x, y = view(s1), view(s2)
                if x != y:
                    raise Wrong(f"{how}\n原来的函数把它变成 {x}\n你的函数把它变成   {y}")
            elif a != b:
                raise Wrong(f"{how}\n原来的函数返回 {a}，你的函数返回 {b}")
        return f"{len(cases)} 组参数，和原来的函数结果相同"
    return test


def words_at(addr: int, n: int):
    return lambda sim: [rvsim.s32(int.from_bytes(sim.ram[addr + 4 * k:addr + 4 * k + 4], "little")) for k in range(n)]


AT = 0x8000
STRINGS = ["a b c", "", " ", "nospace", "  two  words ", "\t not a tab ", "x" * 40 + " y"]
ARRAYS = [[1, 2, 3, 4], [1, 2, 3], [7], [], [5, -5], [rng.randrange(-99, 99) for _ in range(11)]]
GUESS = [("f1", same("f1", [((x,), None, f"f1({x})", None) for x in (5, -5, 0, 1, -1, 2147483647, -2147483647)])),
         ("f2", same("f2", [((AT,), {AT: t.encode() + b"\0"}, f"f2({t!r})".replace("'", '"'), None) for t in STRINGS])),
         ("f3", same("f3", [((AT + 4, len(v)), {AT: b"".join((x & 0xFFFF_FFFF).to_bytes(4, "little") for x in [99, *v, 88])}, f"f3(v, {len(v)})，v 原来是 {v}（前后各放了一个哨兵 99、88）",
                             words_at(AT, len(v) + 2)) for v in ARRAYS]))]


class Pair:
    """guess.s 和读者的 guess.c 编译出来的样子。"""

    def __init__(self, path: Path):
        import cc
        img = rvasm.assemble((HERE / "guess.s").read_text(encoding="utf-8"))
        self.old = object.__new__(cc.Program)
        self.old.code, self.old.base, self.old.arch, self.old.symbols = img.data, 0, "rv32i", img.symbols
        self.new = cc.Program(path, HERE / "build" / "guess", opt="-O1")


# ─────────────────────────────── 乘除法 ───────────────────────────────
VALUES = [0, 1, 2, 3, 7, 0x7FFF_FFFF, 0x8000_0000, 0x8000_0001, 0xFFFF_FFFF, 0xFFFF_FFF9, 0x1234_5678, 0xDEAD_BEEF]
NAMES = rvsim.MULDIV


def m_muldiv(m):
    for f3, name in enumerate(NAMES):
        for a in VALUES:
            for b in VALUES:
                want, got = rvsim.ALU[name](a, b) & 0xFFFF_FFFF, m.muldiv(f3, a, b)
                if not isinstance(got, int) or got & 0xFFFF_FFFF != want:
                    sa, sb = rvsim.s32(a), rvsim.s32(b)
                    more = ("除以 0 不报错，结果是规定好的" if b == 0 else "有符号除法向 0 取整，余数的符号跟着被除数" if name in ("div", "rem") and (sa < 0) != (sb < 0) else
                            "只有 a 当有符号数，b 是无符号的" if name == "mulhsu" else "")
                    raise Wrong(f"{name}：a = {h32(a)}（{sa}），b = {h32(b)}（{sb}）\n应得 {h32(want)}，你得到 {h32(got & 0xFFFF_FFFF) if isinstance(got, int) else repr(got)}" + (f"\n{more}" if more else ""))


def m_legal(m):
    check.check_legal(m.legal_m, check.RV32I | set(NAMES))


def m_op_reg(m):
    for name in NAMES:
        words = rvasm.assemble(f"  {name} a0, a1, a2\n  add a3, a1, a2\n  sub a4, a1, a2\n  ebreak\n").words
        cpu = m.Cpu(words)
        cpu.x[11], cpu.x[12] = 1000, 7
        m.run(cpu, 10, m.legal_m)
        for r, op in ((10, name), (13, "add"), (14, "sub")):
            want = rvsim.ALU[op](1000, 7) & 0xFFFF_FFFF
            if cpu.x[r] != want:
                raise Wrong(f"a1 = 1000，a2 = 7，执行 {op} {rvsim.ABI[r]}, a1, a2\n{rvsim.ABI[r]} 应为 {want}，你得到 {cpu.x[r]}")


def m_official(m):
    bad, files = [], sorted((HERE / "um").glob("*.hex"))
    for f in files:
        cpu = m.Cpu(rvsim.read_hex(f))
        try:
            m.run(cpu, 100_000, m.legal_m)
            if not (cpu.halted and cpu.x[3] == 1 and cpu.x[10] == 0):
                bad.append(f"{f.stem}：第 {cpu.x[3] >> 1} 小项不对，在 um/{f.stem}.dump 里找 test_{cpu.x[3] >> 1}")
        except SimError as e:
            bad.append(f"{f.stem}：{e}")
    if bad:
        raise Wrong("\n".join(bad))
    return f"{len(files)} 个全部通过：" + " ".join(f.stem for f in files)


ITEMS = {"stats": [("on_retire", s_count), ("分支", s_branch), ("share", s_share)], "guess": GUESS,
         "mext": [("muldiv", m_muldiv), ("legal_m", m_legal), ("op_reg_m", m_op_reg), ("官方测试", m_official)]}
TITLE = {"stats": "指令统计", "guess": "从汇编猜回 C", "mext": "乘除法"}


class Loaded:
    """给 check.run_items 用：m 是要检查的东西，where 说出错误在哪一行（C 程序没有）。"""

    def __init__(self, m):
        self.m = m

    def where(self, e) -> str:
        return ""


def load(name: str, folder: Path, path: Path):
    """载入要检查的练习；载入不了就抛出 Wrong(原因)。folder 是六步所在的目录，path 是这道练习的文件。"""
    if name == "guess":
        try:
            return Loaded(Pair(path))
        except RuntimeError as e:
            raise Wrong(f"没有编译通过\n{e}") from None
    if name == "mext":
        steps = check.Build(folder)
        for k in range(1, 7):
            if check.check_step(k, steps, loud=False):
                raise Wrong(f"要在六步都做完的模拟器上接着写。第 {k} 步还没有通过：make ex-step{k}")
    try:
        return check.Build(folder, 6 if name == "mext" else 0, {name: path}, more=name)
    except Exception as e:
        raise Wrong(f"载入时出错 {type(e).__name__}：{e}") from None


def main() -> int:
    args = sys.argv[1:]
    name = args[0]
    folder = HERE / (args[args.index("--from") + 1] if "--from" in args else "ex")
    path = folder / f"{name}{'.c' if name == 'guess' else '.py'}"
    if "--swap" in args:
        folder, path = HERE / "sol", Path(args[args.index("--swap") + 1])
    print(f"{TITLE[name]}（{path.parent.name}/{path.name}）")
    try:
        build = load(name, folder, path)
    except Wrong as e:
        print(f"FAIL  {name}：{e}")
        return 1
    bad = check.run_items(ITEMS[name], build)
    print(f"FAIL  {name}：还有 {bad} 项没有通过" if bad else f"PASS  {name}")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
