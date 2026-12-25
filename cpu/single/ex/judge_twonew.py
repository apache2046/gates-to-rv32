"""检查练习 twonew：两条新指令的结果对不对，其余编码是不是仍然非法，原来的 41 个官方测试还过不过（make ex-twonew 调用）。"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
import rvasm  # noqa: E402
from env import tool_env  # noqa: E402

dut = f"DUT={sys.argv[1]}"
B = Path("build")
VVP = f"build/tb_core_single_decoder_{str(Path(sys.argv[1]).parent).replace('/', '_')}.vvp"


def run(text: str) -> tuple[str, int]:
    """在处理器上跑一段程序，返回（打印的内容，停机时的 a0）。"""
    (B / "ex_twonew.hex").write_text("".join(f"{w:08x}\n" for w in rvasm.assemble(text, filename="twonew.s").words))
    regs = B / "ex_twonew.regs"
    regs.unlink(missing_ok=True)
    p = subprocess.run(["vvp", "-n", VVP, "+hex=build/ex_twonew.hex", f"+regs={regs}", "+max=2000"],
                       capture_output=True, text=True, env=tool_env())
    a0 = regs.read_text().split()[10] if regs.exists() else "x"
    return p.stdout, -1 if "x" in a0 else int(a0, 16)


if subprocess.run(["make", "-s", VVP, dut]).returncode:
    sys.exit(1)
out, a0 = run(Path("ex/twonew.s").read_text(encoding="utf-8"))
if "非法指令" in out:
    sys.exit("FAIL  twonew：译码器不认识新指令：" + out.split("\n")[0])
if a0 != 0:
    what = {1: "lwx 取回来的数不对", 2: "lwx 的偏移是负数时，取回来的数不对", 3: "addpc 的结果不对，应当是它自己的地址加上 rs2"}
    sys.exit(f"FAIL  twonew：{what.get(a0, '程序没有正常停机')}")
for f3, f7 in ((1, 0), (2, 1), (0, 32), (7, 0), (3, 0), (4, 0), (5, 0), (6, 0), *((f, 1 << k) for k in range(7) for f in (0, 2))):
    out, _ = run(f".insn r CUSTOM_0, {f3}, {f7}, a1, a2, a3\nebreak\n")
    if "非法指令" not in out:
        sys.exit(f"FAIL  twonew：funct3 = {f3:03b}、funct7 = {f7:07b} 没有定义，应当仍然是非法指令")
p = subprocess.run(["make", "-s", "rvtests", dut], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
print(p.stdout.strip())
if p.returncode:
    sys.exit("FAIL  twonew：原来的指令被改坏了")
print("PASS  twonew：两条新指令都对，别的指令没有受影响")
