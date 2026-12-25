"""这一章几道练习的裁判（平时用 make ex-名字）。

    python3 judge.py syscall ex/syscall.s --vvp build/tb_core_trap.vvp

syscall、mulemu：把你写的 handler 接到另一个主程序后面，先在模拟器上一次次地试，每次都查全部寄存器；
clobber、wake、storm：和中断来的时刻有关，在真的处理器（Icarus 仿真）上跑，并且逐条和模拟器核对。
"""
from __future__ import annotations

import contextlib
import io
import random
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import rvasm  # noqa: E402
import rvcheck  # noqa: E402
import rvsim  # noqa: E402
from env import tool_env  # noqa: E402

ISA = "rv32i_zicsr_zicntr"
B = Path("build/judge")
VVP = ""
rng = random.Random(14)
CORNERS = [0, 1, 2, 3, 0xFFFFFFFF, 0x80000000, 0x7FFFFFFF, 0x10000, 0xFFFF, 0x55555555]


class Fail(Exception):
    """一条要告诉读者的错误。"""


def number() -> int:
    return rng.choice(CORNERS) if rng.random() < 0.3 else rng.getrandbits(32)


def s32(v: int) -> int:
    return rvsim.sx(v, 32)


def assemble(text: str, name: str) -> rvasm.Image:
    try:
        return rvasm.assemble(text, 0, name)
    except rvasm.AsmError as e:
        raise Fail(f"汇编没有通过：\n{e}") from None


# ─────────────────────────────── 在处理器上跑 ───────────────────────────────
class Run:
    """一次仿真的结果：停下来没有，串口上打了什么，停机时的寄存器，每一条退休的指令。"""

    def __init__(self, img: rvasm.Image, name: str, limit: int = 20000, vvp: str = ""):
        B.mkdir(parents=True, exist_ok=True)
        hexf, trace, regs = B / f"{name}.hex", B / f"{name}.trace", B / f"{name}.regs"
        for p in (trace, regs):
            p.unlink(missing_ok=True)
        hexf.write_text("".join(f"{w:08x}\n" for w in img.words), encoding="utf-8")
        p = subprocess.run(["vvp", "-n", vvp or VVP, f"+hex={hexf}", f"+trace={trace}", f"+regs={regs}", f"+max={limit}"],
                           capture_output=True, text=True, env=tool_env(), stdin=subprocess.DEVNULL)
        self.said, self.hex, self.trace = p.stdout, hexf, trace
        self.stopped = "停机：" in p.stdout
        self.uart = re.split(r"停机：|超时：|非法指令：", p.stdout)[0]
        self.x = [int(t, 16) if re.fullmatch("[0-9a-f]+", t) else None for t in regs.read_text().split()] if regs.exists() else [None] * 32
        self.lines = trace.read_text().split("\n") if trace.exists() else []
        self.cycles = int(m.group(1)) if (m := re.search(r"共 (\d+) 个周期", p.stdout)) else limit

    def interrupts(self, number: int) -> int:
        return sum(t.endswith(f" I{number:x}") for t in self.lines)

    def lockstep(self) -> str:
        """逐条和模拟器核对；一致返回空串，否则返回报告。"""
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            code = rvcheck.main([str(self.hex), "--trace", str(self.trace), "--isa", ISA, "--name", "核对"])
        return said.getvalue().rstrip() if code else ""


# ─────────────────────────────── 只要 handler ───────────────────────────────
def handler_of(path: str) -> str:
    text = Path(path).read_text(encoding="utf-8")
    m = re.search(r"^handler:", text, re.M)
    if not m:
        raise Fail(f"{path} 里没有 handler: 这个标号")
    return text[m.start():]


def with_main(path: str, trapping: str, extra: str = "") -> rvasm.Image:
    """很短的主程序，加上读者的 handler。寄存器由裁判直接写进模拟器，所以主程序里只有那条要陷入的指令。"""
    return assemble(f"main:   {trapping}\nafter:  ebreak\n{extra}{handler_of(path)}", path)


def trap_once(img: rvasm.Image, x: list[int], limit: int = 5000) -> tuple[rvsim.Sim, int]:
    """寄存器装好 x，从 main 执行一条会引发异常的指令，一直跑到回来。返回模拟器和 handler 用的指令数。"""
    sim = rvsim.Sim("small", ISA)
    sim.load_words(img.words)
    sim.x[1:] = x[1:]
    sim.csr["mtvec"] = img.symbols["handler"]
    after, main_ = img.symbols["after"], img.symbols["main"]
    n = 0
    try:
        sim.step()
        while sim.pc != after:
            if sim.pc == main_:
                raise Fail("handler 返回到了引发异常的那条指令本身：再执行一次，又是异常，没完没了。mepc 要加 4")
            if n >= limit:
                raise Fail(f"handler 执行了 {limit} 条指令还没有返回，pc 停在 0x{sim.pc:x}")
            r = sim.step()
            if sim.halted:
                return sim, n
            if r.trap is not None:
                raise Fail(f"handler 自己又引发了异常：pc = 0x{r.pc:x}，{rvsim.disasm(r.insn, r.pc)}，{rvsim.CAUSE_NAMES[r.trap]}")
            n += 1
    except rvsim.SimError as e:
        raise Fail(f"handler 里出错：{e}") from None
    return sim, n


def same_registers(sim: rvsim.Sim, x: list[int], but: dict[int, int], what: str) -> None:
    for i in range(1, 32):
        want = but.get(i, x[i])
        if sim.x[i] != want:
            name = rvsim.ABI[i]
            why = "结果不对" if i in but else "handler 弄坏了它"
            raise Fail(f"{what}：返回之后 {name} 应为 0x{want:08x}（{s32(want)}），现在是 0x{sim.x[i]:08x}（{s32(sim.x[i])}）。{why}")


def ex_syscall(path: str) -> str:
    img = with_main(path, "ecall")
    cases = [(k, number(), number()) for k in (1, 2) for _ in range(20)] + [(k, 5, 3) for k in (0, 3, 99)]
    for service, a0, a1 in cases:
        x = [0] + [number() for _ in range(31)]
        x[2], x[10], x[11], x[17] = 0x8000, a0, a1, service
        want = {1: a0 + a1, 2: a0 - a1}.get(service, -1) & rvsim.MASK
        sim, _ = trap_once(img, x)
        same_registers(sim, x, {10: want}, f"a7 = {service}，a0 = {s32(a0)}，a1 = {s32(a1)}")
    text = Path(path).read_text(encoding="utf-8")
    r = Run(assemble(text, path), "syscall")
    if not r.stopped or r.x[10] != 42:
        raise Fail(f"换过的主程序都对了，可是文件里原来的主程序在处理器上没有得到 a0 = 42（得到 {r.x[10]}）")
    return f"{len(cases)} 次调用全部正确，其余寄存器一个没变；在处理器上跑也对"


def ex_mulemu(path: str) -> str:
    handler_of(path)
    total = most = n = 0
    pairs = [(rng.randrange(32), rng.randrange(32), rng.randrange(32)) for _ in range(60)]
    pairs += [(0, 10, 11), (5, 5, 5), (2, 2, 6), (6, 6, 7), (10, 10, 10), (31, 1, 2), (12, 0, 11), (7, 30, 0)]
    for rd, rs1, rs2 in pairs:
        x = [0] + [number() for _ in range(31)]
        x[2] = 0x7000 + 16 * rng.randrange(256)                     # sp：真的能当栈用的地址
        what = f"mul {rvsim.ABI[rd]}, {rvsim.ABI[rs1]}, {rvsim.ABI[rs2]}"
        img = with_main(path, f"mul x{rd}, x{rs1}, x{rs2}")
        sim, k = trap_once(img, x)
        if sim.halted:
            raise Fail(f"{what}：handler 没有认出这条 mul，停在了 0x{sim.pc:x} 的 ebreak")
        want = {rd: x[rs1] * x[rs2] & rvsim.MASK} if rd else {}
        same_registers(sim, x, want, f"{what}（{s32(x[rs1])} × {s32(x[rs2])}）")
        total, n, most = total + k, n + 1, max(most, k)
    for word, name in ((0xFFFFFFFF, "0xffffffff"), (0x02B51533, "mulh a0, a0, a1"), (0x02B54533, "div a0, a0, a1"), (0x04B50533, "funct7 = 2")):
        sim, _ = trap_once(with_main(path, f".word {word:#x}"), [0] + [0x7000] * 31)
        if not sim.halted:
            raise Fail(f"{name} 不是 mul，应当跳到 give_up，你的 handler 却把它当成处理好了")
    init = "".join(f"        li x{i}, {s32(number())}\n" for i in range(1, 32))
    big = "        la t0, handler\n        csrw mtvec, t0\n" + init + "        la sp, stack_top\n"
    big += "".join(f"        mul x{rng.randrange(1, 32)}, x{rng.randrange(32)}, x{rng.randrange(32)}\n" for _ in range(12)) + "        ebreak\n"
    r = Run(assemble(big + handler_of(path), path), "mulemu", 60000)
    if not r.stopped or r.lockstep():
        raise Fail("模拟器上全对，在处理器上却不对：\n" + (r.lockstep() or r.said[-300:]))
    print(f"  平均每条 mul 用掉 {total / n:.0f} 条指令，最多 {most} 条")
    return f"{len(pairs)} 种寄存器组合全部正确，别的非法指令没有误认；在处理器上跑也对"


# ─────────────────────────────── 和中断的时刻有关的 ───────────────────────────────
def with_equ(text: str, name: str, value: int) -> str:
    out, n = re.subn(rf"^(\s*\.equ\s+{name},\s*)\S+", rf"\g<1>{value}", text, flags=re.M)
    if n != 1:
        raise Fail(f"程序里应当有一行 .equ {name}")
    return out


def ex_clobber(path: str) -> str:
    text = Path(path).read_text(encoding="utf-8")
    words = [int(w, 16) for line in re.findall(r"^(?:words:)?\s*\.word\s+(0x.*)$", text, re.M) for w in line.split(",")]
    want = 0
    for w in words:
        want = (want + w) & rvsim.MASK
        want = (want << 5 | want >> 27) & rvsim.MASK
    good, first, hits = 0, "", 0
    periods = range(60, 161)
    for p in periods:
        r = Run(assemble(with_equ(text, "PERIOD", p), path), "clobber")
        hits += r.interrupts(7)
        if r.stopped and r.x[10] == want and not r.lockstep():
            good += 1
            continue
        got = "程序没有停下来" if not r.stopped else f"a0 = {r.x[10]:08x}" if r.x[10] is not None else "a0 是 x"
        first = first or f"PERIOD = {p} 时{got}，应为 {want:08x}"
    if good < len(periods):
        raise Fail(f"{len(periods)} 种间隔里，{good} 种算对了，{len(periods) - good} 种算错。第一个错的：{first}")
    if hits < 100:
        raise Fail(f"一共只响应了 {hits} 次中断：要改的是 handler，不是把中断关掉")
    return f"{len(periods)} 种间隔、{hits} 次中断，每一次都算对"


def ex_wake(path: str) -> str:
    text = Path(path).read_text(encoding="utf-8")
    r = Run(assemble(text, path), "wake", 6000)
    soft = r.interrupts(3)
    if not soft:
        raise Fail("软件中断一次也没有进来过。mie 的第 3 位打开了吗？msip 写了吗？")
    if not r.stopped:
        raise Fail(f"程序没有停下来：软件中断进来了 {soft} 次，串口上是 {r.uart[:40]!r}。" + ("请求撤掉了吗？" if soft > 20 else "主程序等到 flag 了吗？"))
    if r.uart != "****":
        raise Fail(f"串口上应当正好是 '****'，现在是 {r.uart!r}")
    if soft != 4 or r.x[9] != 12:
        raise Fail(f"应当是 4 次软件中断、12 次定时器中断，现在是 {soft} 次、{r.x[9]} 次")
    where = 0                                                  # 正在哪一种中断的 handler 里；0 是主程序
    for t in (line.split() for line in r.lines if line):
        where = int(t[-1][1:], 16) if t[-1].startswith("I") else where
        if t[4] == "10000000" and t[5] != "0" and where != 3:
            raise Fail(f"* 是{'定时器中断的 handler ' if where else '主程序'}打的。它是慢活，应当由软件中断的 handler 来做")
        where = 0 if t[1] == "30200073" else where
    if r.lockstep():
        raise Fail("结果对了，但和模拟器逐条核对不一致：\n" + r.lockstep())
    for p in (111, 173, 400):
        q = Run(assemble(with_equ(text, "PERIOD", p), path), "wake", 20000)
        if not q.stopped or q.uart != "****":
            raise Fail(f"PERIOD 换成 {p} 就不对了：串口上是 {q.uart[:40]!r}")
    return "主程序被叫醒 4 次，中断的次数分毫不差；换三种间隔也对"


def ex_storm(path: str) -> str:
    m = re.search(r"^PERIOD\s*=\s*(\d+)", Path(path).read_text(encoding="utf-8"), re.M)
    if not m:
        raise Fail("文件里应当有一行 PERIOD = 某个数")
    p = int(m.group(1))
    timer = Path("prog/timer.s").read_text(encoding="utf-8")

    def ends(period: int) -> bool:
        return Run(assemble(with_equ(timer, "PERIOD", period), "timer.s"), "storm", 5000).stopped
    if not ends(p):
        raise Fail(f"PERIOD = {p} 时，5000 个周期之后程序还没有停下来")
    if ends(p - 1):
        raise Fail(f"PERIOD = {p} 停得下来，可是 {p - 1} 也停得下来：还能更小")
    return f"PERIOD = {p} 停得下来，{p - 1} 就停不下来了"


def main() -> int:
    global VVP
    name, path = sys.argv[1], sys.argv[2]
    VVP = sys.argv[sys.argv.index("--vvp") + 1] if "--vvp" in sys.argv else ""
    try:
        said = globals()[f"ex_{name}"](path)
    except Fail as e:
        print(f"FAIL  {name}：{e}")
        return 1
    print(f"PASS  {name}：{said}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
