"""练习 updown、skidtb 的裁判：你交的是测试台，它来检查测试台。

    python3 -B judge_tb.py updown ex/updown.sv

正确的设计必须放行，写错的每一份都必须报错。漏掉的只报编号，不说错在哪里。
"""
import sys

from mutlib import limited

TASKS = {"updown": ("tb_updown", "updown.sv", [f"bugs/updown_{i}.sv" for i in range(1, 12)]),
         "skidtb": ("tb_skid", "skid.sv", [f"bugs/skid_{i}.sv" for i in range(1, 5)])}


def run(top, dut, bench):
    """返回 放行 / 报错 / 停不下来 / 编译不过，以及输出。"""
    rc, out = limited(["iverilog", "-g2012", "-s", top, "-o", "build/judge.vvp", dut, bench], 60)
    if rc:
        return "编译不过", out
    rc, out = limited(["vvp", "-n", "build/judge.vvp"], 5)
    if rc < 0:                                  # 用完了 5 秒 CPU 时间，被停掉了
        return "停不下来", ""
    if rc or "FAIL" in out:
        return "报错", out
    return ("放行" if "PASS" in out else "没有说 PASS"), out


def main():
    top, good, bugs = TASKS[sys.argv[1]]
    bench = sys.argv[2]
    verdict, out = run(top, good, bench)
    if verdict != "放行":
        print(out.rstrip())
        print(f"FAIL  {sys.argv[1]}：正确的 {good} 应当放行，你的测试台{verdict}")
        return 1
    print(f"  ✓ 正确的 {good}：放行")
    missed = []
    for i, bug in enumerate(bugs, 1):
        verdict, _ = run(top, bug, bench)
        if verdict != "报错":
            missed.append(f"{i} 号（{verdict}）")
    print(f"  {'✓' if not missed else '✗'} 写错的 {len(bugs)} 份：抓住 {len(bugs) - len(missed)} 份" + ("，漏掉 " + "、".join(missed) if missed else ""))
    print(f"FAIL  {sys.argv[1]}：还有漏掉的" if missed else f"PASS  {sys.argv[1]}：该放行的放行，该抓住的都抓住了")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
