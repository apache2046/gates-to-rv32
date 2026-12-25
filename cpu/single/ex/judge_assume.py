"""检查练习 assume（make ex-assume 调用）：python3 ex/judge_assume.py 环境.sv

一个好的验证环境，正确的处理器要通过，改坏的每一份都要被它抓住。
"""
import subprocess
import sys

env = sys.argv[1]
missed = []
for bug in ("", "core_single__jalr", "lsu__lane", "lsu__lh", "core_single__bge", "decoder__far"):
    name = "fv_assume_" + (bug or "good")
    p = subprocess.run(["make", "-s", "fv", "DEPTH=3", f"FVFLAGS=--env {env} --name {name}"] + ([f"BUG={bug}"] if bug else []),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    out = p.stdout.strip()
    if "没有得出结论" in out or "形式验证" not in out:                     # 环境自己写错了：语法、信号名
        sys.exit(f"{out}\nFAIL  assume：环境跑不起来")
    passed = p.returncode == 0
    if not bug and not passed:
        sys.exit(f"{out}\nFAIL  assume：正确的处理器没有通过，前提太松或者不对")
    print(f"{'通过' if passed else '抓住'}    {bug or '正确的处理器'}" + ("" if passed else "：" + out.split("断言 ")[1].split("（")[0]))
    if bug and passed:
        missed.append(bug)
if missed:
    sys.exit(f"FAIL  assume：{'、'.join(missed)} 是错的，这个环境却证明它没有问题")
print("PASS  assume：正确的通过，五份有错的全部抓住")
