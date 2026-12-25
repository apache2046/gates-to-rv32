#!/usr/bin/env python3
"""rvcheck.py、rvtests.py、rv_dtb.py 的测试：python3 -B tools/tests/test_rvcheck.py

  1. 一份正确的退休记录通过；把任意一行的任意一列改错，都要被抓住，而且指出的就是那一条指令
  2. 少一条、多一条、在中断关着时响应中断、停机时寄存器不对，都要被抓住；中断和设备的读数听处理器的
  3. rvtests：一个假的“RTL 仿真”（其实是 rvsim，可以故意弄坏）跑官方测试；弄坏了要报出是第几小项
  4. 设备树：写出来再读回来不变；和 QEMU 给 virt 机器生成的设备树对照同样的几个设备（没有 QEMU 就跳过）
"""
from __future__ import annotations

import contextlib
import io
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import rv_dtb  # noqa: E402
import rvcheck  # noqa: E402
import rvgen  # noqa: E402
import rvsim  # noqa: E402
import rvtests  # noqa: E402

checks = 0
failures: list[str] = []


def check(ok: bool, what: str) -> None:
    global checks
    checks += 1
    if not ok:
        failures.append(what)


def quietly(main, args: list[str]) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(args)
    return code, out.getvalue()


def trace_checker(tmp: Path) -> None:
    k = rvgen.Knobs(length=250, map="platform", irq=150, mix={"soft": 3})
    program = tmp / "p.hex"
    program.write_text("".join(f"{w:08x}\n" for w in rvgen.assemble(rvgen.generate(3, k), k).words))
    sim, good = rvsim.Sim("platform"), []
    sim.load_hex(program)
    sim.run(100_000, lambda r: good.append(r.line()))
    regs = [f"{v:08x}" for v in sim.x]
    check(any(" I7" in t for t in good) and any(" T" in t for t in good), "测试用的程序里应当既有中断又有异常")

    def judge(lines: list[str], final: list[str] = regs) -> tuple[int, str]:
        (tmp / "t").write_text("\n".join(lines) + "\n")
        (tmp / "r").write_text("\n".join(final) + "\n")
        return quietly(rvcheck.main, [str(program), "--trace", str(tmp / "t"), "--regs",
                                      str(tmp / "r"), "--map", "platform", "--name", "p"])

    code, out = judge(good)
    check(code == 0 and f"PASS  p：{len(good)} 条指令，与 rvsim 逐条一致" in out, f"正确的记录没有通过：{out}")
    code, out = judge([t.replace(" I7", " I").replace(" T2", " T") for t in good])
    check(code == 0, f"T、I 不写编号也应当接受：{out}")

    # 每一列各改错几处：挑这一列有内容的行
    columns = ["pc", "机器码", "目的寄存器", "写回的值", "写的地址", "写掩码", "写的数据"]
    zero = {2: "x00", 3: "00000000", 4: "00000000", 5: "0", 6: "00000000"}
    devices = ("0200", "0c00", "1000")
    for c, name in enumerate(columns):
        rows = [i for i,
                t in enumerate(good) if t.split()[c] != zero.get(c)
                and not (c == 3 and int(t.split()[1], 16) & 0x7F in (0x03, 0x73))]
        for i in (rows[0], rows[len(rows) // 3], rows[len(rows) // 2], rows[-2]):
            t = good[i].split()
            if c in (4, 5, 6) and t[4].startswith(devices):
                continue
            old = t[c]
            t[c] = (f"{int(old, 16) ^ 1:0{len(old)}x}" if c != 2
                    else f"x{(int(old[1:]) + 1) % 32:02d}")
            code, out = judge(good[:i] + [" ".join(t)] + good[i + 1:])
            check(code == 1 and f"第 {i + 1} 条指令不一致" in out, f"{name}在第 {i + 1} 条改错了：{out}")
    code, out = judge(good[:3] + ["deadbeef" + good[3][8:]] + good[4:])
    check("第 4 条指令不一致" in out and out.count("\n      一致    ") == 3,
          f"前三条一致，错的就是第 4 条（从 1 数起）：{out}")
    at = next(i for i, t in enumerate(good) if " T" in t)
    code, out = judge(good[:at] + [good[at].split(" T")[0]] + good[at + 1:])
    check(code == 1 and f"第 {at + 1} 条指令不一致" in out, f"漏报了一次异常：{out}")
    at = next(i for i, t in enumerate(good) if " I7" in t)
    code, out = judge(good[:at] + [good[at].replace(" I7", " I3")] + good[at + 1:])
    check(code == 1, f"中断的编号错了：{out}")
    code, out = judge(good[:100] + good[101:])
    check(code == 1 and "第 101 条指令不一致" in out, f"少了一条：{out}")
    code, out = judge(good[:101] + good[100:])
    check(code == 1 and "第 102 条指令不一致" in out, f"多了一条：{out}")
    code, out = judge(good[:-40])
    check(code == 1 and "程序还没有停机" in out, f"记录提前结束：{out}")
    code, out = judge(good + good[-1:])
    n = len(good)
    check(code == 1 and f"第 {n} 条指令已经停机，处理器却还在执行第 {n + 1} 条" in out,
          f"停机以后还在执行：{out}")
    code, out = judge(good, regs[:10] + [f"{sim.x[10] ^ 1:08x}"] + regs[11:])
    check(code == 1 and "停机时 a0" in out, f"最后的寄存器不对：{out}")
    code, out = judge([t.replace(t.split()[3], "xxxxxxxx") if i == 60 else t for i,
                       t in enumerate(good)])
    check(code == 1, f"写回了 x：{out}")
    code, out = judge([good[0] + " I7"] + good[1:])
    check(code == 1 and "第 1 条指令：处理器在中断关着的时候" in out, f"中断关着时响应中断：{out}")


FAKE = '''
import sys
sys.path.insert(0, {tools!r})
import rvsim
hexf, trace, regs = sys.argv[1:4]
{bug}
sim = rvsim.Sim("small")
sim.load_hex(hexf)
with open(trace, "w") as f:
    sim.run(200000, lambda r: f.write(r.line() + "\\n"))
open(regs, "w").write("".join(f"{{v:08x}}\\n" for v in sim.x))
print("共 12 个周期")
'''


def test_runner(tmp: Path) -> None:
    fake = tmp / "fake.py"
    command = f"{sys.executable} -B {fake} {{hex}} {{trace}} {{regs}}"

    def judge(bug: str, *args: str) -> tuple[int, str]:
        fake.write_text(FAKE.format(tools=str(ROOT / "tools"), bug=bug))
        return quietly(rvtests.main, ["--cmd", command, "--out", str(tmp / "out"), *args])

    code, out = judge("", "add", "beq", "lh", "sll")
    check(code == 0 and "4 / 4 通过" in out and "48 个周期" in out, f"假的 RTL 没有错，却没通过：{out}")
    code, out = judge("rvsim.ALU['sll'] = lambda a, b: a << (b & 15)", "add", "sll")
    check(code == 1 and "FAIL  small/rv32ui/sll  第 " in out and "1 / 2 通过" in out, f"sll 错了：{out}")
    # 结论是对的，中间却多做了事：只有逐条对照看得出来
    code, out = judge("""
old = rvsim.Sim.step
def step(self, *a, **k):
    r = old(self, *a, **k)
    r.mem_wdata ^= r.order == 50
    return r
rvsim.Sim.step = step""", "add")
    check(code == 1 and "第 50 条指令不一致" in out, f"退休记录里多写了一个数：{out}")
    code, out = judge("sys.exit('boom')", "add")
    check(code == 1 and "boom" in out, f"仿真程序自己出错：{out}")
    code, out = quietly(rvtests.main,
                        ["--py", "--map", "platform", "--isa", "rv32i_zicsr", "--suite", "rv32um"])
    check(code == 1 and "没有符合条件的测试" in out, f"没有 M 扩展时不应当跑 rv32um：{out}")
    code, out = quietly(rvtests.main, ["--py", "--map", "platform", "--suite", "course",
                                       "--skip", "irq_plic,csr_map"])
    check(code == 0 and "2 / 2 通过" in out, f"--skip：{out}")


def device_tree(tmp: Path) -> str:
    tree = rv_dtb.platform(ram=32 << 20, timebase=1_000_000)
    blob = rv_dtb.flatten(tree)
    back = rv_dtb.parse(blob)
    check(rv_dtb.show(back) == rv_dtb.show(tree), "设备树写出来再读回来，内容变了")
    check(len(blob) % 4 in range(4) and int.from_bytes(blob[4:8], "big") == len(blob), "文件头里的总长度不对")

    def find(node: rv_dtb.Node, path: str) -> dict:
        for name in path.split("/"):
            node = next(c for c in node.children if c.name == name)
        return node.props

    check(find(back, "memory@80000000")["device_type"] == b"memory\0", "device_type 的下划线不能变成减号")
    reg = find(back, "memory@80000000")["reg"]
    check(reg == bytes.fromhex("00000000 80000000 00000000 02000000"), "内存大小不对")
    if not shutil.which("qemu-system-riscv32"):
        return "（没有 QEMU，跳过了和它的设备树对照）"
    f = tmp / "qemu.dtb"
    subprocess.run(["qemu-system-riscv32", "-M", f"virt,dumpdtb={f}", "-bios", "none", "-display",
                    "none"], check=True, capture_output=True)
    qemu = rv_dtb.parse(f.read_bytes())
    check(rv_dtb.show(rv_dtb.parse(rv_dtb.flatten(qemu))) == rv_dtb.show(qemu),
          "QEMU 的设备树读进来再写出去，内容变了")
    for mine, theirs, props in [("soc/serial@10000000", "soc/serial@10000000",
                                 ("compatible", "reg", "interrupts", "clock-frequency")),
                                ("soc/clint@2000000", "soc/clint@2000000", ("compatible", "reg")),
                                ("soc/plic@c000000", "soc/interrupt-controller@c000000",
                                 ("compatible", "#interrupt-cells")),
                                ("soc/test@100000", "soc/test@100000", ("compatible", "reg")),
                                ("poweroff", "poweroff", ("compatible", "value", "offset")),
                                ("reboot", "reboot", ("compatible", "value", "offset")),
                                ("memory@80000000", "memory@80000000", ("device_type",)),
                                ("cpus/cpu@0", "cpus/cpu@0", ("device_type", "reg", "compatible"))]:
        for p in props:
            check(find(back, mine)[p] == find(qemu, theirs)[p], f"{mine} 的 {p} 和 QEMU 的不同")
    return "（设备树和 QEMU 的对照过）"


def main() -> int:
    with tempfile.TemporaryDirectory() as t:
        trace_checker(Path(t))
        test_runner(Path(t))
        note = device_tree(Path(t))
    for f in failures[:20]:
        print("FAIL ", f)
    names = "rvcheck、rvtests、rv_dtb"
    print(f"FAIL  {names}：{checks} 项检查，{len(failures)} 项不对" if failures
          else f"PASS  {names}：{checks} 项检查{note}")
    return bool(failures)


if __name__ == "__main__":
    sys.exit(main())
