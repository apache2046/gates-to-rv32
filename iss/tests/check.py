#!/usr/bin/env python3
"""iss 的全部自测（在 iss/ 里运行 make check；也可以 make check TESTS="lockstep cli" 只跑几项）。

  official   官方指令测试和课程自己写的测试，两种地图
  lockstep   逐条对照类：一致的不误报，改错任何一个字段都当场抓住
  decode     执行部分和反汇编表互相核对；压缩指令的展开表和 Python 的那张表（另外写的）逐项比较
  python     每个测试程序的退休记录和 --trace 输出，与 Python 模拟器逐行相同
  loader     同一个程序装成 ELF、hex、二进制，结果相同；坏文件要报错
  cli        命令行：--expect、--mem、--script、退出码、死循环和等不到中断的情形
  console    终端当串口用：接在一个假终端上，按键、退出、恢复终端的设置、终端突然没了
  verilator  retire_t 打包、拆包（要有 verilator）
"""
from __future__ import annotations

import os
import pty
import select
import subprocess
import sys
import tempfile
import termios
import time
from pathlib import Path

ISS_DIR = Path(__file__).resolve().parents[1]
ROOT = ISS_DIR.parent
sys.path.insert(0, str(ROOT / "tools"))
import env  # noqa: E402
import rv_rvc  # noqa: E402
import rvasm  # noqa: E402
import rvsim  # noqa: E402

ISS = ISS_DIR / "build/iss"
HEX = ROOT / "cpu/tests/hex"
problems: list[str] = []


def expect(ok: bool, what: str) -> bool:
    if not ok:
        problems.append(what)
    return ok


def run(*cmd, without: tuple = ()) -> subprocess.CompletedProcess:
    """运行一个命令；without 里的环境变量不传给它。"""
    variables = {k: v for k, v in env.tool_env().items() if k not in without}
    return subprocess.run([str(c) for c in cmd], cwd=ISS_DIR, env=variables,
                          stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          errors="replace")


def forward(p: subprocess.CompletedProcess, what: str) -> None:
    """子测试自己打印结论：原样转述，失败就记一笔。"""
    print("  " + p.stdout.strip().replace("\n", "\n  "))
    expect(p.returncode == 0, f"{what} 没有通过 {p.stderr[-500:]}")


def official() -> str:
    forward(run(sys.executable, "-B", ROOT / "tools/rvtests.py", "--iss"), "指令测试")
    return ""


def lockstep() -> str:
    for kind in ("small", "platform"):
        files = [f for f in sorted((HEX / kind).rglob("*.hex")) if f.stem != "ma_data"]
        forward(run(ISS_DIR / "build/test_lockstep", kind, *files), f"逐条对照类（{kind}）")
    return ""


def decode() -> str:
    forward(run(ISS_DIR / "build/test_decode"), "译码核对")
    n, words, csrs = 0, 0, {}
    for line in run(ISS_DIR / "build/test_decode", "--table").stdout.splitlines():
        code, full, text = line.split(" ", 2)
        if code == "csr":
            csrs[int(full, 16)] = text
            continue
        if code == "insn":
            expect(text == rvsim.disasm(int(full, 16), 0x1000),
                   f"{full} 反汇编成 {text}，Python 说是 {rvsim.disasm(int(full, 16), 0x1000)}")
            words += 1
            continue
        c = rv_rvc.expand(int(code, 16))
        want = 0
        if c:
            imm = c.imm >> 12 & 0xFFFFF if c.like == "lui" else 1 if c.like == "ebreak" else c.imm
            want = rvasm.encode(c.like, (c.rd, c.rs1, c.rs2, imm))
        expect(int(full, 16) == want, f"{code} 展开成 {full}，Python 的表说是 {want:08x}")
        expect(text == rvsim.disasm(int(code, 16), 0x1000),
               f"{code} 反汇编成 {text}，Python 说是 {rvsim.disasm(int(code, 16), 0x1000)}")
        n += 1
    expect(csrs == rvsim.CSR_NAMES | rvsim.OTHER_CSRS, "CSR 的名字表和 rvsim.py 不同")
    expect(csrs == {num: name for name, num in rvasm.CSRS.items()}, "CSR 的名字表和 rvasm.py 不同")
    return f"{n} 个 16 位编码的展开和反汇编、{words} 个 32 位编码的反汇编、{len(csrs)} 个 CSR 的名字，与 Python 版相同"


def python() -> str:
    n = total = 0
    with tempfile.TemporaryDirectory() as tmp:
        for f in sorted(HEX.rglob("*.hex")):
            if f.stem == "ma_data":                            # Python 版不支持不对齐的访存
                continue
            kind = f.relative_to(HEX).parts[0]
            lines = Path(tmp) / "lines"
            trace = run(ISS, "--map", kind, "--trace", "--quiet", "--lines", lines,
                        f).stdout.splitlines()
            sim, want_lines, want_trace = rvsim.Sim(kind), [], []
            sim.load_hex(f)
            sim.run(1_000_000,
                    lambda r: (want_lines.append(r.line()), want_trace.append(rvsim.trace_line(r))))
            for what, got, want in (("退休记录", lines.read_text().splitlines(), want_lines),
                                    ("--trace", trace, want_trace)):
                at = next((i for i, (g, w) in enumerate(zip(got, want)) if g != w),
                          None if len(got) == len(want) else min(len(got), len(want)))
                if at is not None:
                    expect(False, f"{f.stem} 的{what}第 {at + 1} 行不同：\n    C++    {got[at:][:1]}\n"
                                  f"    Python {want[at:][:1]}")
            n, total = n + 1, total + sim.count
    return f"{n} 个程序、{total} 条指令，两个模拟器逐行相同"


def loader() -> str:
    text = """
        la a0, x
        lw a1, 0(a0)
        lw a2, 4(a0)
        li t0, 0x100000
        li t1, 0x5555
        sw t1, 0(t0)
        .data
x:      .word 0x11223344, 0x55667788
"""
    img = rvasm.assemble(text, 0x8000_0000)
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "p.hex").write_text("".join(f"{w:08x}\n" for w in img.words))
        (t / "p.bin").write_bytes(img.data)
        (t / "bytes.hex").write_text("// 每行一个字节\n" + "".join(f"{b:02x}\n" for b in img.data))
        half = len(img.words) // 2                             # 分成两段，用 @下标 跳着放，次序也反过来
        parts = [(half, img.words[half:]), (0, img.words[:half])]
        (t / "at.hex").write_text("".join(f"@{a:x}\n" + " ".join(f"{w:08x}" for w in ws) + "\n"
                                          for a, ws in parts))
        head = bytes([0x7F, 0x45, 0x4C, 0x46, 1, 1, 1]) + bytes(9)
        word = lambda *v: b"".join(x.to_bytes(4, "little") for x in v)     # noqa: E731
        elf = head + word(0xF3 << 16 | 2, 1, 0x8000_0000, 52, 0, 0, 0x20 << 16 | 52, 1, 0)
        # 虚地址故意和物理地址不同
        elf += word(1, 84, 0xC000_0000, 0x8000_0000, len(img.data), len(img.data) + 64, 7, 4)
        (t / "p.elf").write_bytes(elf + img.data)
        for name in ("p.hex", "p.bin", "bytes.hex", "at.hex", "p.elf"):
            p = run(ISS, "--expect", "a1=0x11223344,a2=0x55667788", t / name)
            expect(p.returncode == 0, f"{name}：{p.stdout}{p.stderr}")
        p = run(ISS, "--load", f"{t / 'p.bin'}@0x80001000", "--pc", "0x80001000", "--expect",
                "a1=0x11223344", t / "p.hex")
        expect(p.returncode == 0, f"--load / --pc：{p.stdout}{p.stderr}")
        (t / "x64.elf").write_bytes(elf[:4] + b"\2" + elf[5:] + img.data)
        (t / "short.elf").write_bytes(elf + img.data[:-8])
        (t / "bad.hex").write_text("0123456789abcdef01\n")
        for name, args, says in [("x64.elf", [], "不是 32 位"), ("short.elf", [], "不完整"),
                                 ("bad.hex", [], "写法不对"), ("none.hex", [], "打不开"),
                                 ("p.hex", ["--ram", "16"], "放不进 RAM"),
                                 ("p.hex", ["--bogus"], "不认识的选项"),
                                 ("p.hex", ["--isa", "rv32q"], "看不懂的指令集"),
                                 ("p.hex", ["--ram", "12z"], "看不懂的数"),
                                 ("p.hex", ["--expect", "q0=1"], "没有这个寄存器")]:
            p = run(ISS, *args, t / name)
            expect(p.returncode == 2 and says in p.stderr,
                   f"{name} {args}：应当报错“{says}”，却是 {p.returncode} {p.stderr}")
    return "5 种文件、9 种错误"


def cli() -> str:
    n = 0

    def case(text: str, args: list, code: int, says: list[str], kind: str = "platform") -> None:
        nonlocal n
        n += 1
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "p.hex"
            base = 0x8000_0000 if kind == "platform" else 0
            f.write_text("".join(f"{w:08x}\n" for w in rvasm.assemble(text, base).words))
            p = run(ISS, "--map", kind, *args, f)
            for s in says:
                expect(s in p.stdout + p.stderr, f"cli {args}：输出里没有“{s}”：\n{p.stdout}{p.stderr}")
            expect(p.returncode == code,
                   f"cli {args}：退出码 {p.returncode}，应为 {code}\n{p.stdout}{p.stderr}")

    end = "li t0, 0x100000\n li t1, {}\n sw t1, 0(t0)\n"
    case("li a0, 5\n li a1, -1\n ebreak\n", ["--expect", "a0=5,x11=-1"], 0,
         ["停机：ebreak", "PASS  a0=5"], "small")
    case("li a0, 5\n ebreak\n", ["--expect", "a0=6"], 1, ["FAIL  a0 = 0x00000005，应为 0x00000006"],
         "small")
    case("ecall\n", [], 2, ["pc=0x00000000", "ecall"], "small")
    case("li a0, 0x40000000\n lw a1, 0(a0)\n", [], 2, ["读访问错误", "40000000"], "small")
    case("li a0, 1\n mul a0, a0, a0\n ebreak\n", [], 2, ["非法指令"], "small")
    case("li a0, 3\n mul a0, a0, a0\n ebreak\n", ["--isa", "rv32im", "--expect", "a0=9"], 0, [],
         "small")
    case("li t0, 0x10000000\n li t1, 'A'\n sb t1, 0(t0)\n li sp, 64\n sw t1, 0(sp)\n ebreak\n",
         ["--mem", "64:1"], 0, ["A停机", "mem[00000040] = 00000041"], "small")
    case(end.format("0x5555"), [], 0, ["代码 0"])
    case(end.format("7 << 16 | 0x3333"), [], 7, ["代码 7"])
    case("j .\n".replace(".", "0x80000000"), ["--max", "1000"], 3, ["没有停机", "共执行 1000 条"])
    # mtvec = 0：handler 的入口取不到指令
    case("unimp\n", ["--max", "1000"], 3, ["死循环"])
    case("wfi\n j 0x80000000\n", ["--max", "1000"], 3, ["停在 wfi"])
    case("li t0, 0x30000000\n sw t0, 4(t0)\n lw a0, 4(t0)\n" + end.format("0x5555"),
         ["--device", "0x30000000:0x100", "--expect", "a0=0"], 0, [])
    case("li a0, 0x80000100\n sw a0, 2(a0)\n lw a1, 2(a0)\n" + end.format("0x5555"),
         ["--misaligned", "--expect", "a1=0x80000100"], 0, [])
    # 定时器：--time-div 10 时，mtime 走得慢十倍
    case("li t0, 0x0200bff8\n li t1, 1000\n1: addi t1, t1, -1\n bnez t1, 1b\n lw a0, 0(t0)\n"
         + end.format("0x5555"),
         ["--time-div", "10", "--expect", "a0=200"], 0, [])
    # 剧本：程序问两次，每次把收到的一行原样送回
    echo = ("li s0, 0x10000000\n li s1, 2\nask: li a0, '?'\n sb a0, 0(s0)\n"
            "get: lbu a1, 5(s0)\n andi a1, a1, 1\n beqz a1, get\n lbu a0, 0(s0)\n sb a0, 0(s0)\n"
            "li a1, 10\n bne a0, a1, get\n"
            "addi s1, s1, -1\n bnez s1, ask\n")
    with tempfile.TemporaryDirectory() as tmp:
        play = Path(tmp) / "play.txt"
        play.write_text("# 剧本\n< ?\n> hello\n< ?\n> bye\n", encoding="utf-8")
        case(echo + end.format("0x5555"), ["--script", play, "--max", "2000000"], 0,
             ["?hello\n?bye\n", "剧本：等到“?”，约 0.0 百万条指令"])
        # 等的文字不会出现：不能提前敲
        play.write_text("< !\n> hello\n", encoding="utf-8")
        case(echo + end.format("0x5555"), ["--script", play, "--max", "100000"], 3,
             ["没有停机", "剧本：还没有做完，停在 < !"])
    case(echo + end.format("0x5555"), ["--input", "one\\ntwo\\n"], 0, ["?one\n?two\n"])
    case("csrr a0, mhartid\n fence.i\n" + end.format("0x5555"), ["--stats"], 0,
         ["mhartid  读", "fence.i", "CSR（1 种）"])
    return f"{n} 种用法"


def console() -> str:
    text = """
        li s0, 0x10000000
get:    lbu a1, 5(s0)
        andi a1, a1, 1
        beqz a1, get
        lbu a0, 0(s0)
        sb a0, 0(s0)
        j get
"""
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "echo.hex"
        f.write_text("".join(f"{w:08x}\n" for w in rvasm.assemble(text, 0x8000_0000).words))

        def start() -> tuple[int, int, subprocess.Popen]:
            master, slave = pty.openpty()
            return master, slave, subprocess.Popen([str(ISS), str(f)], stdin=slave, stdout=slave)

        def seen(master: int, wanted: bytes) -> bytes:
            """终端上出现的字，最多等 20 秒。"""
            got, end = b"", time.monotonic() + 20
            while wanted not in got and time.monotonic() < end:
                if select.select([master], [], [], 0.1)[0]:
                    got += os.read(master, 4096)
            return got

        def settings(slave: int) -> list:
            now = termios.tcgetattr(slave)
            now[3] &= ~getattr(termios, "PENDIN", 0)             # macOS 自己记的状态，不是设置
            return now

        master, slave, p = start()
        end = time.monotonic() + 20
        while termios.tcgetattr(slave)[3] & termios.ICANON and time.monotonic() < end:
            time.sleep(0.02)                                     # 等它把终端改成逐键输入
        os.write(master, b"a")
        got = seen(master, b"a")
        expect(got == b"a", f"console：按一个键，程序应当马上收到并送回，终端上却是 {got}")
        os.write(master, b"\x03\x01\x01z")
        got = seen(master, b"z")
        expect(got == b"\x03\x01z", f"console：Ctrl-C、两次 Ctrl-A 应当交给程序，终端上却是 {got}")
        os.write(master, b"\x01x")
        got = seen(master, "没有停机".encode())
        expect(p.wait(20) == 3, f"console：Ctrl-A x 应当退出，退出码却是 {p.returncode}：{got}")
        fresh = pty.openpty()
        expect(settings(slave) == settings(fresh[1]), "console：退出以后，终端的设置没有恢复")
        for fd in (master, slave, *fresh):
            os.close(fd)

        master, slave, p = start()
        os.close(slave)
        os.write(master, b"b")
        seen(master, b"b")
        os.close(master)
        try:
            p.wait(20)
        except subprocess.TimeoutExpired:
            p.kill()
            expect(False, "console：终端没有了，它还在空转")
    return "按键、退出、恢复终端、终端消失"


def verilator() -> str:
    if not env.which("verilator"):
        return "没有 verilator，跳过"
    with tempfile.TemporaryDirectory() as tmp:
        # make CXX=… 选的编译器不传给 Verilator：它的编译选项是照着自己的那个编译器配的
        p = run("verilator", "--cc", "--exe", "--build", "-Wno-fatal", "--top-module", "pack_top",
                "-Mdir", tmp, "-o", "sim", "-CFLAGS", f"-std=c++17 -I{ISS_DIR}",
                ISS_DIR / "tests/pack_top.sv", ISS_DIR / "tests/pack_main.cpp",
                ISS_DIR / "build/libiss.a", without=("CXX", "MAKEFLAGS", "MAKEOVERRIDES"))
        if expect(p.returncode == 0, f"verilator：{p.stdout[-800:]}{p.stderr[-1500:]}"):
            forward(run(Path(tmp) / "sim"), "retire_t 拆包")
    return ""


def main() -> int:
    tests = [official, lockstep, decode, python, loader, cli, console, verilator]
    wanted = sys.argv[1:]
    for name in wanted:
        if name not in [t.__name__ for t in tests]:
            sys.exit(f"没有 {name} 这项测试；有 {' '.join(t.__name__ for t in tests)}")
    for t in tests:
        if wanted and t.__name__ not in wanted:
            continue
        before = len(problems)
        said = t()
        if said:
            print(f"  {'PASS' if len(problems) == before else 'FAIL'}  {t.__name__}：{said}")
    for p in problems[:20]:
        print("FAIL  " + p)
    print("PASS  iss 自测全部通过" if not problems else f"FAIL  iss 自测：{len(problems)} 处不对")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
