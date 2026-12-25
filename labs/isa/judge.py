"""这一章练习的裁判：把你写的函数汇编好，放进模拟器，像真正的调用者那样一次次调用它。

    python3 judge.py max ex/max.s          检查一道练习（平时用 make ex-max）

每次调用之前，除了参数、ra 和 sp，所有寄存器都装满垃圾值；调用之后检查：
  返回值（或者数组、串口的内容）对不对；s0 – s11、sp、gp、tp 有没有还原；有没有写到不该写的地方。
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import rvasm  # noqa: E402
import rvsim  # noqa: E402

DATA, STACK_LOW, STACK, HOME, F = 0x8000, 0xC000, 0xE000, 0xF000, 0xF100   # 数据、栈、返回地址、练习 map 用的函数 f
SAVED = [2, 3, 4, 8, 9, *range(18, 28)]                                    # sp gp tp s0 – s11：谁用谁还原
ABI = rvsim.ABI


class Fail(Exception):
    """一条要告诉读者的错误。"""


def s32(v: int) -> int:
    return rvsim.sx(v, 32)


def words(values) -> bytes:
    return b"".join((v & 0xFFFFFFFF).to_bytes(4, "little") for v in values)


def short(values, n=12) -> str:
    return "[" + ", ".join(map(str, values[:n])) + (f", … 共 {len(values)} 个" if len(values) > n else "") + "]"


class Program:
    """一份汇编源文件：机器码、符号，以及每个地址来自第几行。"""

    def __init__(self, path: str, func: str):
        text = Path(path).read_text(encoding="utf-8")
        try:
            asm = rvasm.Assembler(0, False, path)
            asm.scan(text)
            asm.layout()
            self.img = asm.emit()
        except rvasm.AsmError as e:
            raise Fail(f"汇编没有通过：\n{e}") from None
        self.line = {}
        for st in asm.stmts["text"]:
            addr = asm.start["text"] + st.offset
            for size in st.sizes:
                self.line[addr] = st.line
                addr += size
        self.source = text.split("\n")
        if func not in self.img.symbols:
            raise Fail(f"{path} 里没有标号 {func}:，不知道该调用谁")
        if len(self.img.data) > DATA:
            raise Fail("程序太长了，放不下")
        self.func, self.entry = func, self.img.symbols[func]

    def at(self, pc: int) -> str:
        n = self.line.get(pc)
        return f"第 {n} 行（{' '.join(rvasm.strip_comment(self.source[n - 1]).split())}）" if n else f"地址 0x{pc:x}"

    def call(self, args: list[int], mem: dict[int, bytes] | None = None, writable: list[tuple[int, int]] | None = None,
             uart: bool = False, limit: int = 30000) -> "Result":
        """调用一次。writable 列出允许它写的地址段；栈总是可以写。出错时抛出 Fail。"""
        sim = rvsim.Sim()
        sim.load_words(self.img.words)
        sim.load_words([0x0010_0073], HOME)                       # 返回地址那里放一条 ebreak
        sim.load_words(CALLEE.words, F)
        for addr, data in (mem or {}).items():
            sim.ram[addr:addr + len(data)] = data
        for i in range(1, 32):                                    # 垃圾值：每个寄存器都不一样，而且不像地址
            sim.x[i] = (0x5AFE_0000 if i in SAVED else 0xDEAD_0000) | i
        sim.x[1], sim.x[2] = HOME, STACK
        for i, v in enumerate(args):
            sim.x[10 + i] = v & 0xFFFFFFFF
        before = list(sim.x)
        allowed = [(STACK_LOW, STACK), *(writable or [])] + ([(0x1000_0000, 0x1000_0001)] if uart else [])
        known, lost = {0, 1, 2, *range(10, 10 + len(args))}, set()        # 赋过值的寄存器；调用 f 之后不能再指望的
        doubt, reads, depth, n, last = "", set(), 0, 0, self.entry        # depth：正在第几层调用里
        sim.pc = self.entry
        while sim.pc != HOME:
            pc, mine = sim.pc, sim.pc in self.line
            if not mine and not F <= pc < F + len(CALLEE.data):
                raise Fail(f"{self.at(last)}之后跳到了 0x{pc:08x}，那里不是你的程序")
            if n >= limit:
                raise Fail(f"执行了 {limit} 条指令还没有返回，停在{self.at(pc)}附近。循环的结束条件对吗？")
            i = rvsim.decode(int.from_bytes(sim.ram[pc:pc + 4], "little"))
            if mine and i:
                doubt = doubt or self.suspicious(pc, i, known, lost)
                if i.name == "jalr" and i.rd == 0 and i.rs1 == 1 and depth == 0 and sim.x[1] != HOME:
                    raise Fail(f"{self.at(pc)}：这时 ra 是 0x{sim.x[1]:08x}，不是调用者给你的返回地址 0x{HOME:08x}。\n"
                               "      你调用过别的函数，ra 在那时就被改掉了：进来时先把它存到栈上，回去之前取出来")
            if i and i.name in ("jal", "jalr"):
                depth += (i.rd == 1) - (i.rd == 0 and i.rs1 == 1 and i.name == "jalr")
            try:
                r = sim.step()
            except rvsim.SimError as e:
                raise Fail(f"{self.at(pc)}出错：{str(e).split('：', 1)[-1]}{doubt}") from None
            if sim.halted:
                raise Fail(f"{self.at(pc)}：函数里执行到了 ebreak。函数做完事要用 ret 回到调用者")
            if mine:
                known.add(r.rd)
                lost.discard(r.rd)
            else:                                                 # f 可以随便改临时寄存器和参数寄存器
                lost |= {*range(5, 8), *range(11, 18), *range(28, 32)}
            size = r.mem_wmask.bit_length()
            if size and mine and not any(a <= r.mem_addr and r.mem_addr + size <= b for a, b in allowed):
                raise Fail(f"{self.at(pc)}往 0x{r.mem_addr:08x} 写了 {size} 个字节，那里不全是给你写的地方{doubt}")
            if r.mem_rmask and mine:
                reads |= set(range(r.mem_addr, r.mem_addr + r.mem_rmask.bit_length()))
            last, n = pc, n + 1
        for i in SAVED:
            if sim.x[i] != before[i]:
                why = "进来时是多少，回去时也要是多少" if i == 2 else "它归调用者所有：要么别用，要么先存到栈上、回去之前取出来"
                raise Fail(f"返回之后 {ABI[i]} 变了（原来 0x{before[i]:08x}，现在 0x{sim.x[i]:08x}）。{why}")
        return Result(sim, n, doubt, reads)

    def suspicious(self, pc: int, i, known: set, lost: set) -> str:
        """这条指令读了一个没有赋过值、或者已经被 f 弄乱的寄存器：先记下来，出错时提醒。"""
        for r, name in ((i.rs1, "rs1"), (i.rs2, "rs2")):
            if name not in i.operands or r == 0 or name == "rs2" and i.name in rvsim.STORES and r in SAVED:
                continue                                          # 把 s 寄存器存到栈上不算“用到”它
            if r in lost:
                return f"\n      留意{self.at(pc)}：它用到了 {ABI[r]}，可是 {ABI[r]} 在调用 f 的时候已经被改掉了"
            if r not in known:
                return f"\n      留意{self.at(pc)}：它用到了 {ABI[r]}，可是在这之前没有给 {ABI[r]} 赋过值"
        return ""


class Result:
    def __init__(self, sim, count, doubt, reads):
        self.a0, self.ram, self.count, self.doubt, self.reads = sim.x[10], sim.ram, count, doubt, reads
        self.uart = sim.uart.decode("latin-1")

    def ints(self, addr: int, n: int) -> list[int]:
        return [s32(int.from_bytes(self.ram[addr + 4 * k:addr + 4 * k + 4], "little")) for k in range(n)]


# 练习 map 用的 f(x) = 3x + 1。它完全守规矩：保存寄存器一个没动；临时寄存器和参数寄存器随便用，回来时全是垃圾
CALLEE = rvasm.assemble("""
f:      slli t0, a0, 1
        add  a0, a0, t0
        addi a0, a0, 1
        lui  t0, 0xbad00
        mv   t1, t0
        mv   t2, t0
        mv   t3, t0
        mv   t4, t0
        mv   t5, t0
        mv   t6, t0
        mv   a1, t0
        mv   a2, t0
        mv   a3, t0
        mv   a4, t0
        mv   a5, t0
        mv   a6, t0
        mv   a7, t0
        ret
""", F)

rng = random.Random(9)


def some_arrays() -> list[list[int]]:
    fixed = [[5], [7, 3], [3, 7], [-1, -2, -3], [17, -4, 93, 0, 56, -120, 92, 5], [2**31 - 1, -2**31, 0], [-2**31, 2**31 - 1], [4, 4, 4, 4]]
    return fixed + [[s32(rng.getrandbits(32)) for _ in range(n)] for n in (2, 9, 16, 33)] + [[rng.randrange(-9, 10) for _ in range(20)]]


# ─────────────────────────────── 各道练习 ───────────────────────────────
def ex_max(p: Program) -> str:
    cases, most = some_arrays(), 0
    for v in cases:
        r = p.call([DATA, len(v)], {DATA: words(v)})
        if s32(r.a0) != max(v):
            raise Fail(f"数组 {short(v)}：最大的是 {max(v)}，你的函数返回 {s32(r.a0)}（0x{r.a0:08x}）{r.doubt}")
        most = max(most, r.count)
    return f"{len(cases)} 个数组全部正确"


def ex_strlen(p: Program) -> str:
    texts = [b"", b"a", b"RV32", b"Hello, RV32I!", b"\xe4\xbd\xa0\xe5\xa5\xbd", b"x" * 200, b"0 ", b"line\n"]
    for k, t in enumerate(texts):
        at = DATA + k % 4                                          # 字符串可以从任何地址开始
        r = p.call([at], {DATA: b"\xff" * 300, at: t + b"\0" + b"junk"})
        if r.a0 != len(t):
            show = t.decode("utf-8") if len(t) < 40 else f"{t[:8].decode()}…"
            raise Fail(f"字符串 {show!r}（从 0x{at:x} 开始，{len(t)} 个字节）：应返回 {len(t)}，你的函数返回 {s32(r.a0)}{r.doubt}")
    return f"{len(texts)} 个字符串全部正确"


def ex_sort(p: Program) -> str:
    cases = some_arrays() + [[], list(range(12, 0, -1)), list(range(12))]
    for v in cases:
        guard = 0x1357_2468
        r = p.call([DATA, len(v)], {DATA - 4: words([guard, *v, guard])}, [(DATA, DATA + 4 * len(v))])
        got = r.ints(DATA, len(v))
        if got != sorted(v):
            k = next(i for i in range(len(v)) if got[i] != sorted(v)[i])
            raise Fail(f"数组 {short(v)}\n      排好应当是 {short(sorted(v))}\n      你排成了   {short(got)}（从第 {k} 个开始不对）{r.doubt}")
    return f"{len(cases)} 个数组全部排对，包括空数组和只有 1 个元素的"


def ex_puthex(p: Program) -> str:
    cases = [0, 1, 9, 10, 0xDEADBEEF, 0x89ABCDEF, 0x01234567, 0xFFFFFFFF, 0x80000000, 0x0000_00A0]
    for v in cases:
        r = p.call([v], uart=True)
        if r.uart != f"{v:08x}":
            raise Fail(f"puthex(0x{v:08x}) 应当发出 {f'{v:08x}'!r}，你发出的是 {r.uart!r}{r.doubt}")
    return f"{len(cases)} 个数全部正确"


def ex_map(p: Program) -> str:
    for v in [[1], [0, 1, 2, 3], [-5, 100, 7, 0, 42, 9], [], [rng.randrange(1000) for _ in range(25)]]:
        r = p.call([F, DATA, len(v)], {DATA: words(v)}, [(DATA, DATA + 4 * len(v))])
        want, got = [3 * x + 1 for x in v], r.ints(DATA, len(v))
        if got != want:
            raise Fail(f"数组 {short(v)}，f(x) = 3x + 1\n      应当变成 {short(want)}\n      实际变成 {short(got)}\n"
                       f"      f 返回之后，t0 – t6 和 a1 – a7 里的东西都不能再指望{r.doubt}")
    return "5 个数组全部正确，f 弄乱临时寄存器也不怕"


def ex_memcpy(p: Program) -> str:
    src, dst, total = DATA + 0x400, DATA, 0

    def one(d: int, s: int, n: int):
        body = bytes(rng.randrange(1, 256) for _ in range(n))
        r = p.call([dst + d, src + s, n], {dst: b"\xcc" * 1100, src: b"\xee" * 1100, src + s: body}, [(dst + d, dst + d + n)], limit=60000)
        what = f"memcpy(dst = …{(dst + d) & 15:x}, src = …{(src + s) & 15:x}, n = {n})"
        got = bytes(r.ram[dst + d:dst + d + n])
        if got != body:
            k = next(i for i in range(n) if got[i] != body[i])
            raise Fail(f"{what}：第 {k} 个字节应为 0x{body[k]:02x}，得到 0x{got[k]:02x}{r.doubt}")
        if r.a0 != dst + d:
            raise Fail(f"{what}：应当返回 dst（0x{dst + d:x}），返回的是 0x{r.a0:x}")
        far = [a for a in r.reads if a < STACK_LOW and not (src + s) & ~3 <= a < ((src + s + n + 3) & ~3 if n else src + s & ~3)]
        if far and n:
            raise Fail(f"{what}：读了 0x{far[0]:x}，那个字里一个 src 的字节都没有")
        return r.count
    for d in range(4):
        for s in range(4):
            for n in (0, 1, 2, 3, 4, 5, 7, 8, 11, 16, 31, 64, 100):
                one(d, s, n)
                total += 1
    same = max(one(d, d, 1000) for d in range(4)) / 1000
    diff = max(one(d, s, 1000) for d in range(4) for s in range(4) if d != s) / 1000
    print(f"  {total} 种对齐和长度的组合都正确。抄 1000 个字节，平均每个字节用几条指令（逐个字节抄是 6 条）：")
    print(f"    dst 和 src 除以 4 的余数相同  {same:.2f} 条，要求不超过 1.6\n    余数不同                      {diff:.2f} 条，要求不超过 2.8")
    if same > 1.6:
        raise Fail("余数相同时还不够快：把开头几个字节单独抄掉，两边就都对齐了，然后一次抄 4 个字节")
    if diff > 2.8:
        raise Fail("余数不同时还不够快：每次读一个对齐的字，和上一个字移位拼起来，再整个字写出去")
    return f"{total + 16} 次调用全部正确，速度也达标"


FIELDS = {"R": [(31, 25, "funct7"), (24, 20, "rs2"), (19, 15, "rs1"), (14, 12, "funct3"), (11, 7, "rd"), (6, 0, "opcode")],
          "I": [(31, 20, "imm[11:0]"), (19, 15, "rs1"), (14, 12, "funct3"), (11, 7, "rd"), (6, 0, "opcode")],
          "S": [(31, 25, "imm[11:5]"), (24, 20, "rs2"), (19, 15, "rs1"), (14, 12, "funct3"), (11, 7, "imm[4:0]"), (6, 0, "opcode")],
          "B": [(31, 31, "imm[12]"), (30, 25, "imm[10:5]"), (24, 20, "rs2"), (19, 15, "rs1"), (14, 12, "funct3"), (11, 8, "imm[4:1]"),
                (7, 7, "imm[11]"), (6, 0, "opcode")],
          "U": [(31, 12, "imm[31:12]"), (11, 7, "rd"), (6, 0, "opcode")],
          "J": [(31, 31, "imm[20]"), (30, 21, "imm[10:1]"), (20, 20, "imm[11]"), (19, 12, "imm[19:12]"), (11, 7, "rd"), (6, 0, "opcode")]}


def ex_encode(path: str) -> str:
    bad = total = 0
    for n, raw in enumerate(Path(path).read_text(encoding="utf-8").split("\n"), 1):
        text = raw.split("#")[0].strip()
        if not text:
            continue
        asm, _, mine = (x.strip() for x in text.rpartition("="))
        total += 1
        want = rvasm.encode_one(asm, 0x100)
        kind = {"SH": "R", "L": "I"}.get(k := rvasm.OPCODES[asm.split()[0]][0], k)
        try:
            got = int(mine.replace("_", ""), 16)
        except ValueError:
            raise Fail(f"第 {n} 行：等号右边要写 8 位十六进制数，而不是 {mine!r}") from None
        if got == want:
            print(f"  ✓ {asm:<18} {kind} 型")
            continue
        bad += 1
        print(f"  ✗ {asm:<18} {kind} 型，你写的是 0x{got:08x}" + (f"，那是 {rvsim.disasm(got)}" if rvsim.decode(got) else "，那不是一条合法的指令"))
        for hi, lo, name in FIELDS[kind]:
            a, b = rvasm.bits(got, hi, lo), rvasm.bits(want, hi, lo)
            if a != b:
                w = hi - lo + 1
                print(f"      {name}（第 {f'{hi} – {lo}' if hi > lo else hi} 位）应为 {b:0{w}b}，你写的是 {a:0{w}b}")
    if bad:
        raise Fail(f"{total} 条里还有 {bad} 条不对")
    if total < 6:
        raise Fail(f"文件里只剩 {total} 条：六条都要留着")
    return f"{total} 条全部正确"


def main() -> int:
    name, path = sys.argv[1], sys.argv[2]
    try:
        said = ex_encode(path) if name == "encode" else globals()[f"ex_{name}"](Program(path, name))
    except Fail as e:
        print(f"FAIL  {name}：{e}")
        return 1
    print(f"PASS  {name}：{said}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
