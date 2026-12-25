"""练习 findbug 的裁判：拿你的测试台去测三份 or3。正确的一份要放行，写错的两份都要抓住。

    python3 judge_findbug.py ex/findbug.sv build
"""
import subprocess
import sys

tb, build = sys.argv[1], sys.argv[2]
CASES = [("or3_good", True, "正确的设计"), ("or3_two", False, "漏了一个输入的设计"), ("or3_xor", False, "把或写成了异或的设计")]
bad = 0
for name, good, what in CASES:
    out = f"{build}/findbug_{name}.vvp"
    c = subprocess.run(["iverilog", "-g2012", "-Wall", "-Wno-timescale", "-s", "tb_or3", "-o", out, f"findbug/{name}.sv", tb],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if c.returncode:
        print(c.stdout)
        print("FAIL  测试台没有通过编译")
        sys.exit(1)
    r = subprocess.run(["vvp", "-n", out], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    passed = r.returncode == 0 and "PASS" in r.stdout
    ok = passed == good
    bad += not ok
    verdict = "放行" if passed else "报错"
    print(f"  {'✓' if ok else '✗'} {what}：你的测试台{verdict}{'' if ok else '，应当' + ('放行' if good else '报错')}")
if bad:
    print(f"FAIL  findbug：{bad} 处判断不对。再想想：哪一组输入能让写错的设计露馅？")
    sys.exit(1)
print("PASS  findbug：该放行的放行了，该抓的都抓住了")
