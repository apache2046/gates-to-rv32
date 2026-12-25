"""检查练习 gcd：把开头两个数换成几组别的数，每组都在处理器上跑一遍，看 a0 对不对（make ex-gcd 调用）。"""
import math
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
import rvasm  # noqa: E402
from env import tool_env  # noqa: E402

src, vvp = Path(sys.argv[1]), sys.argv[2]
text = src.read_text(encoding="utf-8")
for a, b in [(1071, 462), (17, 5), (48, 180), (9, 9), (1, 300)]:
    changed = re.sub(r"^(\s*li\s+a0\s*,\s*)\d+", rf"\g<1>{a}", re.sub(r"^(\s*li\s+a1\s*,\s*)\d+", rf"\g<1>{b}", text, count=1, flags=re.M), count=1, flags=re.M)
    try:
        words = rvasm.assemble(changed, filename=str(src)).words
    except Exception as e:  # noqa: BLE001 - 把汇编错误原样告诉读者
        sys.exit(f"FAIL  gcd：汇编不过：{e}")
    Path("build/ex_gcd.hex").write_text("".join(f"{w:08x}\n" for w in words))
    regs = Path("build/ex_gcd.regs")
    regs.unlink(missing_ok=True)
    run = subprocess.run(["vvp", "-n", vvp, "+hex=build/ex_gcd.hex", f"+regs={regs}", "+max=5000"], capture_output=True, text=True, env=tool_env())
    if "停机" not in run.stdout or not regs.exists():
        sys.exit(f"FAIL  gcd：{a} 和 {b}：5000 个周期之内没有停机。循环有没有出口？")
    got = regs.read_text().split()[10]
    if got != f"{math.gcd(a, b):08x}":
        sys.exit(f"FAIL  gcd：{a} 和 {b} 的最大公约数是 {math.gcd(a, b)}，停机时 a0 = {got}（十六进制）")
print("PASS  gcd：五组数的最大公约数都对")
