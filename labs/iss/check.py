"""检查你写的模拟器：一步一步来，哪里不对就说出是哪条指令、应当得到什么。

    python3 check.py step3                             检查 ex/ 里的第 3 步（会先确认前面两步没有问题）
    python3 check.py step3 --from sol                  检查参考答案
    python3 check.py step3 --swap bugs/step3_jalr.py   第 3 步用这个文件，其余用参考答案

标准答案来自 tools/rvsim.py：同一条指令、同样的寄存器和存储器，在两个模拟器里各执行一次，然后逐项比较。
"""
from __future__ import annotations

import importlib.util
import random
import signal
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "tools")]
import rvasm  # noqa: E402
import rvsim  # noqa: E402
from helper import MASK, SimError, Todo  # noqa: E402

ISA_LAB = ROOT / "labs" / "isa"                         # 上一章的程序，拿来当试车的货物
OFFICIAL = ROOT / "cpu" / "tests" / "hex" / "small" / "rv32ui"
TITLE = {1: "取指和译码", 2: "寄存器运算、常数运算、大常数", 3: "条件分支和跳转", 4: "取数和存数", 5: "非法指令、停机和串口", 6: "官方的指令测试"}
CORNERS = [0, 1, 2, 5, 31, 32, 33, 0x7FF, 0x800, 0xFFF, 0x7FFF_FFFF, 0x8000_0000, 0x8000_0001, 0xFFFF_FFFE, 0xFFFF_FFFF, 0x1234_5678]
EBREAK = 0x0010_0073
rng = random.Random(24)


class Wrong(Exception):
    """有一项不对；内容是要告诉读者的话。"""


def h32(v) -> str:
    return f"0x{v:08x}" if isinstance(v, int) and v >= 0 else repr(v)


# ─────────────────────────────── 载入 step1.py … step6.py ───────────────────────────────
class Build:
    """一套六步。swap：某一步换成别的文件；edit：某一步的源代码先做一次替换（故意改错时用）。"""

    def __init__(self, folder: Path, upto: int = 6, swap: dict[int, Path] | None = None, edit: tuple[int, str, str] | None = None, more: str = ""):
        self.files, self.m, self.names = {}, None, []
        for n in [*range(1, upto + 1), *([more] if more else [])]:
            name = f"step{n}" if isinstance(n, int) else n
            path = (swap or {}).get(n) or folder / f"{name}.py"
            text = path.read_text(encoding="utf-8")
            if edit and edit[0] == n:
                assert text.count(edit[1]) == 1, (name, text.count(edit[1]), edit[1])
                text = text.replace(edit[1], edit[2])
            m = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, None))
            m.__file__ = str(path)
            sys.modules[name] = m                       # 后面几步的 from stepN import * 就会找到它
            self.files[str(path)] = text.split("\n")
            exec(compile(text, str(path), "exec"), m.__dict__)
            self.m = m

    def where(self, e: BaseException) -> str:
        """异常是从读者代码的哪一行冒出来的。"""
        for f in reversed(traceback.extract_tb(e.__traceback__)):
            if f.filename in self.files:
                lines = self.files[f.filename]
                try:
                    name = str(Path(f.filename).resolve().relative_to(HERE))
                except ValueError:
                    name = f.filename
                return f"{name} 第 {f.lineno} 行：{lines[f.lineno - 1].strip()}"
        return ""


# ─────────────────────────────── 一条指令的对照 ───────────────────────────────
def experiment(m, text: str, regs: dict | None = None, pc: int = 0x100, mem: dict | None = None, hint=None) -> None:
    """同一条指令、同样的初始状态，在两个模拟器里各执行一次，逐项比较。hint(两边的状态) 可以认出常见的错法。"""
    word = rvasm.encode_one(text, pc)
    x = [0] + [(0x0101_0101 * i) & MASK for i in range(1, 32)]
    for name, v in (regs or {}).items():
        x[rvsim.REG_INDEX[name]] = v & MASK
    x[0] = 0
    mine, ref = m.Cpu(), rvsim.Sim()
    for cpu in (mine, ref):
        cpu.x[:] = x
        cpu.pc = pc
        cpu.ram[pc:pc + 4] = word.to_bytes(4, "little")
        for a, v in (mem or {}).items():
            cpu.ram[a:a + len(v)] = v
    start = bytes(ref.ram)
    i = rvsim.decode(word)
    used = [r for f, r in (("rs1", i.rs1), ("rs2", i.rs2)) if f in i.operands]
    given = "，".join(f"{rvsim.ABI[r]} = {h32(x[r])}" for r in dict.fromkeys(used))
    title = f"执行 {text}" + (f"（地址 0x{pc:x}）" if "." in text.split()[-1] or i.name in ("auipc", "jalr") else "") + (f"，其中 {given}" if given else "")
    ref.step()
    try:
        m.step(mine)
    except SimError as e:
        raise Wrong(f"{title}\n它完全合法，你的模拟器却报错：{e}") from None

    def fail(what: str):
        extra = hint(mine, ref, x, i) if hint else ""
        raise Wrong(f"{title}\n{what}" + (f"\n{extra}" if extra else ""))
    for r in range(32):
        if mine.x[r] != ref.x[r]:
            if r == 0:
                fail(f"x0 应当永远是 0，你把它写成了 {h32(mine.x[r])}")
            if ref.x[r] == x[r]:
                fail(f"不应当动 {rvsim.ABI[r]}，你把它改成了 {h32(mine.x[r])}")
            fail(f"{rvsim.ABI[r]} 应为 {h32(ref.x[r])}，你写成了 {h32(mine.x[r])}" + ("（没有写它）" if mine.x[r] == x[r] else ""))
    if mine.pc != ref.pc:
        fail(f"接下来的 pc 应为 {h32(ref.pc)}，你的是 {h32(mine.pc)}")
    if mine.ram != ref.ram:
        a = next(k for k in range(len(start)) if mine.ram[k] != ref.ram[k])
        fail(f"存储器地址 0x{a:x} 处的字节应为 0x{ref.ram[a]:02x}，你那边是 0x{mine.ram[a]:02x}" + ("（这个字节本来不该动）" if ref.ram[a] == start[a] else ""))


def run_program(m, name: str, want: dict | None = None, uart: str | None = None) -> str:
    """用读者的 step() 从头运行上一章的一个程序，到 ebreak 为止，和 rvsim 逐条对照。"""
    words = rvasm.assemble((ISA_LAB / name).read_text(encoding="utf-8")).words
    mine, ref = m.Cpu(words), rvsim.Sim()
    ref.load_words(words)
    count = 0
    while int.from_bytes(ref.ram[ref.pc:ref.pc + 4], "little") != EBREAK:
        before = ref.pc
        r = ref.step()
        count += 1
        try:
            m.step(mine)
        except SimError as e:
            raise Wrong(f"运行 {name}，第 {count} 条 {rvsim.disasm(r.insn, before)}（地址 0x{before:x}）：你的模拟器报错：{e}") from None
        if mine.x != ref.x or mine.pc != ref.pc:
            k = next((k for k in range(32) if mine.x[k] != ref.x[k]), None)
            diff = f"pc 应为 {h32(ref.pc)}，你的是 {h32(mine.pc)}" if k is None else f"{rvsim.ABI[k]} 应为 {h32(ref.x[k])}，你的是 {h32(mine.x[k])}"
            raise Wrong(f"运行 {name}，第 {count} 条 {rvsim.disasm(r.insn, before)}（地址 0x{before:x}）之后，{diff}")
    if uart is not None and mine.uart.decode("latin-1") != uart:
        raise Wrong(f"运行 {name}：串口上应当出现 {uart!r}，你收到的是 {mine.uart.decode('latin-1')!r}")
    shown = "，".join(f"{k} = {rvsim.s32(mine.x[rvsim.REG_INDEX[k]])}" for k in (want or []))
    for k, v in (want or {}).items():
        assert rvsim.s32(mine.x[rvsim.REG_INDEX[k]]) == v, (name, k, v)
    return f"{name}：{count} 条，{shown}" if shown else f"{name}：{count} 条"


def raises(f, *args) -> bool:
    """这样调用应当抛出 SimError。"""
    try:
        f(*args)
    except SimError:
        return True
    return False


def equal(got, want, what: str, show=repr, more: str = "") -> None:
    if got is None:
        more = "None 的意思是函数没有交出结果：算完以后要写 return"
    if got != want or got is None:
        raise Wrong(f"{what}\n应为 {show(want)}，你得到 {show(got)}" + (f"\n{more}" if more else ""))


# ─────────────────────────────── 第 1 步 ───────────────────────────────
def c1_fields(m):
    for w in [0xFE53_5CE3, 0x00C5_8533, 0xFFFF_FFFF] + [rng.getrandbits(32) for _ in range(50)]:
        equal(m.fields(w), (w >> 7 & 31, w >> 12 & 7, w >> 15 & 31, w >> 20 & 31), f"fields(0x{w:08x})，次序是 rd、funct3、rs1、rs2")


def c1_sign_extend(m):
    for v, n in [(0xFF8, 12), (0x7FF, 12), (0x800, 12), (0, 12), (0x1FF8, 13), (0x80, 8), (0x7F, 8), (0x8000, 16), (0x8000_0000, 32), (0xFFFF_FFFF, 32)]:
        equal(m.sign_extend(v, n), rvsim.sx(v, n), f"sign_extend(0x{v:X}, {n})", str)


def immediate(name: str, forms):
    def check(m):
        for text in forms():
            w = rvasm.encode_one(text, 0x10_0000)
            i = rvsim.decode(w)
            want = i.imm & MASK if name == "imm_u" else i.imm
            got = getattr(m, name)(w)
            more = ""
            if isinstance(got, int) and got != want:
                n = {"imm_s": 12, "imm_b": 13, "imm_j": 21, "imm_u": 32}[name]
                if name != "imm_u" and got == want & (1 << n) - 1:
                    more = f"位都拼对了，差最后一步：sign_extend(…, {n})"
                elif got & 1 and name in ("imm_b", "imm_j"):
                    more = "最低位应当恒为 0：每一段都要多左移一位"
            equal(got, want, f"{text} 的机器码是 0x{w:08x}，{name} 取出的立即数", (lambda v: f"0x{v:x}" if isinstance(v, int) and v >= 0 else repr(v)) if name == "imm_u" else repr, more)
    return check


def c1_fetch(m):
    cpu = m.Cpu([0x1122_3344, 0xAABB_CCDD, 0xFE53_5CE3])
    for pc, want in ((4, 0xAABB_CCDD), (0, 0x1122_3344), (8, 0xFE53_5CE3), (0xFFFC, 0)):
        cpu.pc = pc
        got = m.fetch(cpu)
        more = "字节的次序反了：最低的地址放的是最低的字节" if isinstance(got, int) and got.to_bytes(8, "little")[:4][::-1] == want.to_bytes(4, "little") else ""
        equal(got, want, f"pc = 0x{pc:x} 处的 4 个字节是 {' '.join(f'{b:02x}' for b in cpu.ram[pc:pc + 4])}，fetch(cpu)", h32, more)
    for pc, why in ((2, "不是 4 的倍数"), (0x1_0000, "在存储器外面")):
        cpu.pc = pc
        if not raises(m.fetch, cpu):
            raise Wrong(f"pc = 0x{pc:x} {why}，fetch 应当 raise SimError(说明)，而不是返回一个数")


def c1_step(m):
    seen = []
    probe = 0b0001011                                    # 借用一个 RV32I 不用的操作码
    word = 0xABCD_E000 | probe

    def take(cpu, insn):
        seen.append((insn, cpu.pc, cpu.next_pc))
        if len(seen) == 2:
            cpu.next_pc = 0x40
        if len(seen) == 3:
            cpu.next_pc = -8
    m.EXEC[probe] = take
    try:
        cpu = m.Cpu([word] * 32)
        m.step(cpu)
        if not seen:
            raise Wrong("step 应当取出指令，按操作码在 EXEC 里找到函数，再调用它：EXEC[操作码](cpu, insn)")
        equal(seen[0][0], word, "step 调用 EXEC 里的函数时，第二个参数应当是取出来的机器码", h32)
        equal(seen[0][2], 4, "调用函数之前，cpu.next_pc 应当先设成 pc + 4", str)
        equal(cpu.pc, 4, "一条普通指令执行完，cpu.pc", str)
        m.step(cpu)
        equal(cpu.pc, 0x40, "执行的函数把 cpu.next_pc 改成了 0x40，step 结束时的 cpu.pc", str)
        m.step(cpu)
        equal(cpu.pc, 0xFFFF_FFF8, "跳转算出的 next_pc 是 −8，step 要把它截成 32 位（& MASK）再放进 pc", h32)
        if not raises(m.step, m.Cpu([0xFFFF_FFFF])):
            raise Wrong("遇到 EXEC 里没有的操作码，step 应当 raise SimError(说明)")
    finally:
        m.EXEC.pop(probe, None)


def c1_demo(m):
    w = 0xFE53_5CE3
    rd, f3, rs1, rs2 = m.fields(w)
    return f"拆开 sum.s 里的 0x{w:08x}：操作码 {m.bits(w, 6, 0):07b}，funct3 {f3:03b}，rs1 = x{rs1}，rs2 = x{rs2}，立即数 {m.imm_b(w)}"


# ─────────────────────────────── 第 2 步 ───────────────────────────────
def c2_set_reg(m):
    cpu = m.Cpu()
    for rd, v in ((5, 7), (6, -1), (7, 0x1_0000_0003)):
        m.set_reg(cpu, rd, v)
        equal(cpu.x[rd], v & MASK, f"set_reg(cpu, {rd}, {v if v < 9 else hex(v)}) 之后，x{rd}", h32)
    m.set_reg(cpu, 0, 5)
    equal(cpu.x[0], 0, "set_reg(cpu, 0, 5) 之后，x0", str)


ALU_NAMES = {(0, 0): "add", (0, 1): "sub", (1, 0): "sll", (2, 0): "slt", (3, 0): "sltu", (4, 0): "xor", (5, 0): "srl", (5, 1): "sra", (6, 0): "or", (7, 0): "and"}


def c2_alu(m):
    pairs = [(a, b) for a in CORNERS for b in (0, 1, 4, 31, 33, 0x7FFF_FFFF, 0x8000_0000, 0xFFFF_FFFF)]
    for (f3, alt), name in ALU_NAMES.items():
        for a, b in pairs:
            want = rvsim.ALU[name](a, b) & MASK
            got = m.alu(f3, alt, a, b)
            if not isinstance(got, int) or got & MASK != want:
                more = {"sll": "移位量只看 b 的低 5 位：b & 31", "srl": "移位量只看 b 的低 5 位：b & 31" if b > 31 else "",
                        "sra": "高位要补符号位：先用 signed(a) 变成负数，再右移" if b < 32 else "移位量只看 b 的低 5 位：b & 31",
                        "slt": "slt 比较的是有符号数，先用 signed 转换", "sltu": "sltu 比较的是无符号数，a 和 b 直接比"}.get(name, "")
                raise Wrong(f"{name}（funct3 = {f3}，alt = {alt}），a = {h32(a)}，b = {h32(b)}\n应得 {h32(want)}，你得到 {h32(got & MASK) if isinstance(got, int) else repr(got)}"
                            + (f"\n{more}" if more else ""))


def values(n: int):
    return CORNERS[:n] + [rng.getrandbits(32) for _ in range(n)]


def c2_op_reg(m):
    for name in ("add", "sub", "sll", "slt", "sltu", "xor", "srl", "sra", "or", "and"):
        for v in values(6):
            experiment(m, f"{name} a0, a1, a2", {"a1": v, "a2": rng.choice(CORNERS)})
    experiment(m, "add zero, a1, a2", {"a1": 3, "a2": 4})
    experiment(m, "sub a1, a1, a1", {"a1": 9})


def c2_op_imm(m):
    def hint(mine, ref, x, i):
        if i.name == "addi" and mine.x[i.rd] == (x[i.rs1] - (i.imm & 0xFFF | (-4096 if i.imm < 0 else 0))) & MASK:
            return "你做了减法：第 30 位在 addi 里是立即数的一部分，只有 funct3 = 5 的右移才拿它当开关"
        return ""
    for imm in (5, -5, 1024, 2047, -2048, 0):
        for name in ("addi", "slti", "sltiu", "xori", "ori", "andi"):
            for v in (7, 0x8000_0000, 0xFFFF_FFFF, rng.getrandbits(32)):
                experiment(m, f"{name} t0, t1, {imm}", {"t1": v}, hint=hint)
    for name in ("slli", "srli", "srai"):
        for s in (0, 1, 4, 31):
            for v in (0x8000_0001, 0x7654_3210):
                experiment(m, f"{name} t0, t1, {s}", {"t1": v})
    experiment(m, "addi zero, a0, 1", {"a0": 1})


def c2_upper(name):
    def check(m):
        for v in (0x12345, 0, 1, 0x80000, 0xFFFFF):
            for pc in (0x100, 0x2000):
                experiment(m, f"{name} a0, 0x{v:x}", pc=pc)
    return check


# ─────────────────────────────── 第 3 步 ───────────────────────────────
def c3_taken(m):
    for f3, name in ((0, "beq"), (1, "bne"), (4, "blt"), (5, "bge"), (6, "bltu"), (7, "bgeu")):
        for a in CORNERS:
            for b in (0, 1, 0x7FFF_FFFF, 0x8000_0000, 0xFFFF_FFFF, a):
                want = rvsim.TAKEN[name](a, b)
                got = m.taken(f3, a, b)
                if got is None or bool(got) != want:
                    raise Wrong(f"{name}（funct3 = {f3}），a = {h32(a)}，b = {h32(b)}\n应当{'跳' if want else '不跳'}，你的 taken 返回 {got!r}"
                                + ("\n带 u 的按无符号数比，不带 u 的要先用 signed 转换" if f3 >= 4 else ""))


def jump_hint(mine, ref, x, i):
    if mine.pc == (ref.pc + 4) & MASK:
        return "你的目标多了 4：偏移是相对这条指令自己的地址，不是下一条的"
    if i.name == "jalr" and mine.pc == ref.pc + 1:
        return "jalr 算出目标之后，还要把最低位清零（& ~1）"
    if i.name == "jalr" and i.rd == i.rs1 and mine.pc != ref.pc:
        return "rd 和 rs1 是同一个寄存器：你先写了返回地址，再拿它去算目标。先把目标算好"
    return ""


def c3_branch(m):
    for name in ("beq", "bne", "blt", "bge", "bltu", "bgeu"):
        for a, b in ((5, 5), (3, 9), (0xFFFF_FFFF, 1), (0x8000_0000, 0x7FFF_FFFF)):
            for off in (12, -8, 4092, -256):
                experiment(m, f"{name} a0, a1, .{off:+d}", {"a0": a, "a1": b}, pc=0x2000, hint=jump_hint)


def c3_jal(m):
    for rd in ("ra", "zero", "t0"):
        for off in (12, -8, 0x7FFC, -0x1000, 4):
            experiment(m, f"jal {rd}, .{off:+d}", pc=0x2000, hint=jump_hint)


def c3_jalr(m):
    for rd, rs, a, imm in (("ra", "a0", 0x400, 0), ("ra", "a0", 0x400, 8), ("zero", "ra", 0x40, 0), ("ra", "a0", 0x500, -4), ("ra", "ra", 0x300, 0), ("t0", "t0", 0x300, 16),
                           ("ra", "a0", 0x401, 0), ("ra", "a0", 0x400, 1), ("ra", "a0", 0xFFFF_FFFC, 8)):
        experiment(m, f"jalr {rd}, {imm}({rs})", {rs: a}, hint=jump_hint)


# ─────────────────────────────── 第 4 步 ───────────────────────────────
BLOCK = bytes([0x78, 0x56, 0x34, 0x92, 0x80, 0x7F, 0xFF, 0x00, 0xEF, 0xCD, 0xAB, 0x89, 1, 2, 3, 4])


def c4_check_address(m):
    cpu = m.Cpu()
    for addr, size in ((0, 4), (0xFFFC, 4), (0xFFFE, 2), (0xFFFF, 1), (3, 1), (2, 2)):
        if raises(m.check_address, cpu, addr, size):
            raise Wrong(f"check_address(cpu, 0x{addr:x}, {size}) 不应当报错：地址对齐，也在存储器里")
        m.check_address(cpu, addr, size)
    for addr, size, why in ((1, 4, "不是 4 的倍数"), (2, 4, "不是 4 的倍数"), (3, 2, "不是 2 的倍数"), (0x1_0000, 1, "在存储器外面"), (0x1_0000, 4, "在存储器外面"), (0xFFFF_FFFC, 4, "在存储器外面")):
        if not raises(m.check_address, cpu, addr, size):
            raise Wrong(f"check_address(cpu, 0x{addr:x}, {size})：地址{why}，应当 raise SimError(说明)")


def c4_load(m):
    cpu = m.Cpu()
    cpu.ram[0x40:0x50] = BLOCK
    for addr, size in ((0x40, 4), (0x40, 2), (0x42, 2), (0x43, 1), (0x44, 4), (0x48, 4)):
        want = int.from_bytes(BLOCK[addr - 0x40:addr - 0x40 + size], "little")
        equal(m.load(cpu, addr, size), want, f"从 0x{addr:x} 起的字节是 {' '.join(f'{b:02x}' for b in BLOCK[addr - 0x40:addr - 0x40 + size])}，load(cpu, 0x{addr:x}, {size})", hex)
    if not raises(m.load, cpu, 0x41, 4):
        raise Wrong("load(cpu, 0x41, 4) 的地址没有对齐，应当报错：开头先调用 check_address")


def c4_store(m):
    for addr, size, v in ((0x40, 4, 0x1122_3344), (0x44, 1, 0xAABB_CC55), (0x46, 2, 0xAABB_CCDD), (0x4B, 1, 0xFF)):
        cpu = m.Cpu()
        cpu.ram[0x40:0x50] = BLOCK
        want = bytearray(cpu.ram)
        want[addr:addr + size] = (v & (1 << 8 * size) - 1).to_bytes(size, "little")
        m.store(cpu, addr, size, v)
        if len(cpu.ram) != len(want):
            raise Wrong(f"store 之后存储器的长度变成了 {len(cpu.ram)}：给切片赋值时，左右两边的长度要一样")
        for a in range(0x3C, 0x54):
            if cpu.ram[a] != want[a]:
                raise Wrong(f"store(cpu, 0x{addr:x}, {size}, {h32(v)}) 之后\n地址 0x{a:x} 处的字节应为 0x{want[a]:02x}，你那边是 0x{cpu.ram[a]:02x}"
                            + ("（旁边的字节不该动）" if not addr <= a < addr + size else ""))
    if not raises(m.store, m.Cpu(), 0x42, 4, 1):
        raise Wrong("store(cpu, 0x42, 4, 1) 的地址没有对齐，应当报错：开头先调用 check_address")


def c4_op_load(m):
    def hint(mine, ref, x, i):
        if i.name in ("lb", "lh") and mine.x[i.rd] == ref.x[i.rd] & (0xFF if i.name == "lb" else 0xFFFF):
            return "少了符号扩展：lb、lh 读到的最高位是 1 时，高位要补 1"
        if i.name in ("lbu", "lhu") and mine.x[i.rd] > 0xFFFF:
            return "名字带 u 的高位补 0，不做符号扩展"
        return ""
    for name, offs in (("lw", (0, 4, 8)), ("lb", (0, 3, 4, 6)), ("lbu", (3, 4, 6)), ("lh", (0, 2, 4)), ("lhu", (2, 8))):
        for off in offs:
            experiment(m, f"{name} a0, {off}(a1)", {"a1": 0x400}, mem={0x400: BLOCK}, hint=hint)
            experiment(m, f"{name} a0, {off - 32}(a1)", {"a1": 0x420}, mem={0x400: BLOCK}, hint=hint)
    experiment(m, "lw a1, 0(a1)", {"a1": 0x408}, mem={0x400: BLOCK})
    experiment(m, "lw zero, 0(a1)", {"a1": 0x400}, mem={0x400: BLOCK})
    experiment(m, "lw a0, 8(a1)", {"a1": 0xFFFF_FFFC})


def c4_op_store(m):
    for name, offs in (("sw", (0, 4, -4)), ("sb", (0, 1, 3, -1)), ("sh", (0, 2, -2))):
        for off in offs:
            experiment(m, f"{name} a0, {off}(a1)", {"a0": 0x8899_AABB, "a1": 0x404}, mem={0x400: BLOCK})
    got, cpu = [], m.Cpu([rvasm.encode_one("sb a0, 0(a1)", 0)])
    m.DEVICES[0x2000_0000] = lambda c, byte: got.append(byte)
    try:
        cpu.x[10], cpu.x[11] = 0x1241, 0x2000_0000
        m.step(cpu)
        equal(got, [0x41], "地址 0x20000000 登记在 DEVICES 里，sb 应当调用 DEVICES[addr](cpu, 最低的一个字节)。它收到的")
    finally:
        m.DEVICES.pop(0x2000_0000, None)


# ─────────────────────────────── 第 5 步 ───────────────────────────────
RV32I = set(rvsim.BRANCHES + rvsim.LOADS + rvsim.STORES + rvsim.IMMS + rvsim.SHIFTS + rvsim.REGS + ["lui", "auipc", "jal", "jalr", "fence", "ecall", "ebreak"])


def official_legal(word: int, names=RV32I) -> bool:
    i = rvsim.decode(word) if word & 3 == 3 else None
    return i is not None and i.name in names


def legal_words(names) -> list[int]:
    """names 里的每条指令各来几个随机的编码，再把它们翻转一两位；再加上完全随机的。"""
    good = []
    for name in sorted(names):
        kind, match = rvsim.INSNS[name]
        mask = rvsim.KINDS[kind][0]
        good += [match | rng.getrandbits(32) & ~mask for _ in range(12)]
    near = [w ^ 1 << rng.randrange(32) for w in good for _ in range(6)] + [w ^ 1 << rng.randrange(32) ^ 1 << rng.randrange(32) for w in good for _ in range(3)]
    return good + near + [rng.getrandbits(32) | 3 for _ in range(1500)] + [0, MASK]


def check_legal(f, names) -> int:
    ws = legal_words(names)
    for w in ws:
        want, got = official_legal(w, names), f(w)
        if got is None or bool(got) != want:
            what = rvsim.disasm(w)
            note = f"，也就是 {what}" + ("" if want else "，它不属于这套指令") if not what.startswith(".") else ""
            raise Wrong(f"0x{w:08x}（操作码 {w & 127:07b}，funct3 = {w >> 12 & 7}，funct7 = {w >> 25:07b}）{note}\n应当返回 {want}，你返回 {got!r}")
    return len(ws)


def c5_legal(m):
    check_legal(m.legal, RV32I)


def c5_system(m):
    cpu = m.Cpu([EBREAK])
    m.step(cpu)
    if not cpu.halted:
        raise Wrong("执行 ebreak 之后，cpu.halted 应当是 True")
    equal(cpu.pc, 0, "ebreak 停机之后 pc 应当留在原地（把 next_pc 设成 pc）。cpu.pc", str)
    if not raises(m.step, m.Cpu([0x73])):
        raise Wrong("执行 ecall（0x00000073）应当 raise SimError(说明)")
    experiment(m, "fence")


def c5_uart(m):
    cpu = m.Cpu([rvasm.encode_one("sb a0, 0(a1)", 0)])
    cpu.x[10], cpu.x[11] = 0x0A41, 0x1000_0000
    m.step(cpu)
    equal(bytes(cpu.uart), b"A", "往 0x10000000 写一个字节 0x41 之后，cpu.uart")


def c5_run(m):
    img = rvasm.assemble((ISA_LAB / "sum.s").read_text(encoding="utf-8"))
    cpu = m.Cpu(img.words)
    equal(m.run(cpu), 34, "sum.s 一共执行 34 条指令（包括最后的 ebreak），run(cpu) 返回的条数", str)
    equal(cpu.x[10], 55, "run 完 sum.s，a0", str)
    cpu = m.Cpu([0x6F])                                  # j . —— 原地跳转
    equal(m.run(cpu, 100), 100, "一个停不下来的程序，run(cpu, 100) 返回的条数", str)
    bad = m.Cpu([0x13, 0x02C5_8533, EBREAK])             # nop；mul a0, a1, a2；ebreak
    if not raises(m.run, bad):
        raise Wrong("第二条指令是 0x02c58533（mul，不属于 RV32I），run 应当 raise SimError(说明)，而不是把它当成 add 算下去")
    seen = []
    m.run(m.Cpu([0x13, EBREAK]), 10, lambda w: seen.append(w) or True)
    equal(seen, [0x13, EBREAK], "run(cpu, 10, ok) 应当在执行每条指令之前调用 ok(机器码)。ok 收到的机器码", lambda v: str([hex(w) for w in v]))


# ─────────────────────────────── 第 6 步 ───────────────────────────────
def c6_verdict(m):
    for text, want, what in (("li gp, 1\nli a0, 0\nebreak", 0, "停机时 gp = 1、a0 = 0：通过"), ("li gp, 11\nli a0, 11\nebreak", 5, "停机时 gp = 11 = 2 × 5 + 1：第 5 小项不对"),
                             ("ebreak", -1, "一上来就停机，gp 还是 0：没有结论"), ("li gp, 5\nj .", -1, "永远停不下来：没有结论"), ("li gp, 1\nli a0, 3\nebreak", -1, "gp = 1，可是 a0 不是 0：没有结论")):
        equal(m.run_test(rvasm.assemble(text + "\n").words), want, f"{what}。run_test 返回的数", str)


def official_tests() -> list[Path]:
    return sorted(OFFICIAL.glob("*.hex"))


def c6_official(m):
    bad = []
    files = official_tests()
    for f in files:
        words = rvsim.read_hex(f)
        try:
            n = m.run_test(words)
            if n != 0:
                bad.append(f"{f.stem}：" + (f"第 {n} 小项不对，在 cpu/tests/hex/small/rv32ui/{f.stem}.dump 里找 test_{n}" if n and n > 0 else "没有结论"))
        except SimError as e:
            bad.append(f"{f.stem}：{e}")
    if bad:
        raise Wrong(f"{len(files)} 个里有 {len(bad)} 个没过\n" + "\n".join(bad[:6]) + ("\n……" if len(bad) > 6 else ""))
    names = [f.stem for f in files]
    return f"{len(files)} 个全部通过\n" + "\n".join(" ".join(names[k:k + 14]) for k in range(0, len(names), 14))


def programs(items):
    def check(m):
        return "；".join(run_program(m, name, want, uart) for name, want, uart in items)
    return check


CHECKS = {
    1: [("fields", c1_fields), ("sign_extend", c1_sign_extend),
        ("imm_s", immediate("imm_s", lambda: [f"sw a0, {k}(a1)" for k in (8, -8, 2047, -2048, 31, 32, -1)])),
        ("imm_b", immediate("imm_b", lambda: [f"beq a0, a1, .{k:+d}" for k in (8, -8, 2048, -2048, 4092, -4096, 30, 32)])),
        ("imm_u", immediate("imm_u", lambda: [f"lui a0, 0x{k:x}" for k in (1, 0x12345, 0x80000, 0xFFFFF)])),
        ("imm_j", immediate("imm_j", lambda: [f"jal ra, .{k:+d}" for k in (8, -8, 2048, 4096, -2048, 0xFFFFC, -0x100000, 0x7F000)])),
        ("fetch", c1_fetch), ("step", c1_step), ("试一试", c1_demo)],
    2: [("set_reg", c2_set_reg), ("alu", c2_alu), ("op_reg", c2_op_reg), ("op_imm", c2_op_imm), ("op_lui", c2_upper("lui")), ("op_auipc", c2_upper("auipc")),
        ("运行程序", programs([("first.s", {"a3": 10}, None), ("li.s", {"a0": 5}, None)]))],
    3: [("taken", c3_taken), ("op_branch", c3_branch), ("op_jal", c3_jal), ("op_jalr", c3_jalr),
        ("运行程序", programs([("sum.s", {"a0": 55}, None), ("loop.s", {"a1": 10}, None), ("ifelse.s", {"a2": 8}, None)]))],
    4: [("check_address", c4_check_address), ("load", c4_load), ("store", c4_store), ("op_load", c4_op_load), ("op_store", c4_op_store),
        ("运行程序", programs([("array.s", {"a0": 14}, None), ("switch.s", {"a3": 2}, None), ("fact.s", {"a0": 6}, None)]))],
    5: [("legal", c5_legal), ("op_system", c5_system), ("uart_write", c5_uart), ("run", c5_run), ("运行程序", programs([("hello.s", None, "Hello, RV32I!\n")]))],
    6: [("run_test", c6_verdict), ("官方测试", c6_official)],
}


# 一项没过，用到它的后面几项就先不查：错会一路传下去，只会把话说乱
NEEDS = {"imm_s": "sign_extend", "imm_b": "sign_extend", "imm_j": "sign_extend", "step": "fetch", "op_reg": "alu", "op_imm": "alu", "op_branch": "taken",
         "load": "check_address", "store": "check_address", "op_load": "load", "op_store": "store", "run": "legal"}
WHOLE = ("运行程序", "试一试", "官方测试")                  # 这一步的函数全都对了才做


def width(s: str) -> int:
    return sum(2 if ord(c) > 0x2E80 else 1 for c in s)


def one(name: str, f, build: Build) -> tuple[str, str]:
    """检查一项，返回（标记，说明）。读者的代码不管出什么错，都要变成看得懂的一句话。"""
    def ring(*_):
        raise TimeoutError
    signal.signal(signal.SIGPROF, ring)
    signal.setitimer(signal.ITIMER_PROF, 10)             # 按占用处理器的时间算：电脑忙的时候不会冤枉人
    try:
        return "✓", f(build.m) or ""
    except Todo as e:
        return "·", "还没有写" if str(e) == name else f"{e} 还没有写"
    except Wrong as e:
        return "✗", str(e)
    except TimeoutError:
        return "✗", "算了 10 秒还没有做完：是不是有一个停不下来的循环？"
    except Exception as e:                               # 读者的代码里的错误：说清楚是哪一行
        return "✗", f"Python 报错 {type(e).__name__}：{e}\n{build.where(e)}"
    finally:
        signal.setitimer(signal.ITIMER_PROF, 0)


def run_items(items, build: Build, loud: bool = True) -> int:
    """逐项检查，打印结果，返回没过的项数。"""
    bad, failed = 0, set()
    for name, f in items:
        if name in WHOLE and bad:
            continue
        if NEEDS.get(name) in failed:
            mark, text = "·", f"等 {NEEDS[name]} 通过了再查"
        else:
            mark, text = one(name, f, build)
        if mark != "✓":
            bad += 1
            failed.add(name)
        if loud:
            lines = text.split("\n")
            print(f"  {mark} {name}{' ' * (14 - width(name))}{lines[0]}".rstrip())
            for t in lines[1:]:
                print(" " * 18 + t)
    return bad


def check_step(n: int, build: Build, loud: bool = True) -> int:
    return run_items(CHECKS[n], build, loud)


def main() -> int:
    args = sys.argv[1:]
    n = int(args[0].replace("step", ""))
    folder = HERE / (args[args.index("--from") + 1] if "--from" in args else "ex")
    swap = None
    if "--swap" in args:
        path = Path(args[args.index("--swap") + 1])
        folder, swap = HERE / "sol", {n: path}
    where = next(iter((swap or {}).values()), None) or f"{folder.name}/step{n}.py"
    print(f"第 {n} 步  {TITLE[n]}（{where}）")
    try:
        build = Build(folder, n, swap)
    except SyntaxError as e:
        print(f"FAIL  step{n}：{Path(e.filename).name} 第 {e.lineno} 行有语法错误：{e.msg}\n      {(e.text or '').strip()}")
        return 1
    except Exception as e:
        print(f"FAIL  step{n}：载入时出错 {type(e).__name__}：{e}")
        return 1
    for k in range(1, n):
        if check_step(k, build, loud=False):
            print(f"FAIL  step{n}：第 {k} 步还没有通过，先把它做完：make ex-step{k}")
            return 1
    bad = check_step(n, build)
    if bad:
        print(f"FAIL  step{n}：还有 {bad} 项没有通过" + ("（后面运行程序的检查先跳过了）" if n != 6 else ""))
        return 1
    print(f"PASS  step{n}" + ("：接着做下一步，ex/step" + str(n + 1) + ".py" if n < 6 else "：你的模拟器通过了官方的全部测试"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
