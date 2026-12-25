"""检查练习 shorter：功能不能变（官方测试加随机程序），最长的组合路径不超过 LIMIT 级门（make ex-shorter 调用）。"""
import re
import subprocess
import sys

LIMIT = 52
dut = f"DUT={sys.argv[1]}"


def make(*args: str) -> tuple[int, str]:
    p = subprocess.run(["make", "-s", *args, dut], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return p.returncode, p.stdout


for what, args in (("官方指令测试", ["rvtests"]), ("随机程序", ["random", "N=10"])):
    rc, out = make(*args)
    if rc:
        print(out.strip())
        sys.exit(f"FAIL  shorter：{what}没有通过，先把功能改对")
rc, out = make("depth")
m = re.search(r"最长的组合路径：(\d+) 级门", out)
if rc or not m:
    sys.exit("FAIL  shorter：量不出最长的路：\n" + out)
print(out.strip())
if int(m.group(1)) > LIMIT:
    sys.exit(f"FAIL  shorter：功能是对的，但最长的路还有 {m.group(1)} 级，要不超过 {LIMIT} 级")
print(f"PASS  shorter：测试全部通过，最长的路 {m.group(1)} 级，不超过 {LIMIT} 级")
