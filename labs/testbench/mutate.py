"""给测试台打分：把 fifo.sv 自动改坏一百多次，每次只改一处，看几种测试各抓得住多少。

    python3 -B mutate.py                 打分；谁放过了哪些，记在 build/mut/alive.txt
    python3 -B mutate.py --list          只列出全部改法，不跑

最后一种测试也没抓住的，再交给求解器判断（same.sv）：是测试台漏了，还是改了也看不出来。
"""
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from mutlib import limited, mutants

DESIGN = Path("fifo.sv")
RUNS = [("directed", "tb_directed", []),
        ("directed+more", "tb_directed", ["+more"]),
        ("random", "tb_random", []),
        ("mix", "tb_random", ["+mix"]),
        ("mix+flags", "tb_random", ["+mix", "+flags"]),
        ("mix+flags+reset", "tb_random", ["+mix", "+flags", "+reset"])]
WORK = Path("build/mut")


def folder(no):
    d = WORK / f"{no:03d}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def test(no, text):
    """编译一份设计，每种测试各跑一遍，返回每种测试的结论：抓住、放过、空跑（放过，而且一个数都没有读出来）。编译不过返回 None。"""
    dut = folder(no) / DESIGN
    dut.write_text(text, encoding="utf-8")
    for top in ("tb_directed", "tb_random"):
        rc, _ = limited(["iverilog", "-g2012", "-s", top, "-o", str(folder(no) / f"{top}.vvp"), str(dut), "fifo_cov.sv", f"{top}.sv"], 60)
        if rc:
            return None
    result = []
    for _, top, plus in RUNS:
        rc, out = limited(["vvp", "-n", str(folder(no) / f"{top}.vvp"), *plus])
        caught = rc != 0 or "PASS" not in out                # 报错、挂住、没有说 PASS，都算抓住
        result.append("抓住" if caught else "空跑" if "读出 0 个" in out else "放过")
    return result


def judge(no, text):
    """改过的和原来的有没有要紧的不同？求解器要么证明没有，要么给出一串输入。"""
    d = folder(no)
    for name, source in (("good", DESIGN.read_text(encoding="utf-8")), ("bad", text)):
        (d / f"{name}.sv").write_text(re.sub(r"\bmodule fifo\b", f"module {name}", source), encoding="utf-8")
    (d / "same.sv").write_text(Path("same.sv").read_text(encoding="utf-8"), encoding="utf-8")
    (d / "same.sby").write_text("[options]\nmode prove\nvcd off\naigsmt none\n[engines]\nabc pdr\n[script]\nread -formal good.sv bad.sv same.sv\nprep -top same\n"
                                "[files]\ngood.sv\nbad.sv\nsame.sv\n", encoding="utf-8")
    _, out = limited(["sby", "-f", "same.sby"], 300, d)
    return "等价" if "DONE (PASS" in out else "漏洞" if "DONE (FAIL" in out else "说不准"


def main():
    todo = mutants(DESIGN.read_text(encoding="utf-8"))
    if "--list" in sys.argv:
        for no, what, _ in todo:
            print(f"第 {no:>2} 行  {what}")
        return
    if set(test(0, DESIGN.read_text(encoding="utf-8")) or ["编译不过"]) != {"放过"}:
        sys.exit(f"FAIL  没有改过的 {DESIGN} 都通不过，打分没有意义")
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda i: test(i + 1, todo[i][2]), range(len(todo))))
    rows = [(i + 1, no, what, text, c) for i, ((no, what, text), c) in enumerate(zip(todo, found)) if c is not None]
    print(f"{DESIGN} 改坏 {len(todo)} 处，{len(todo) - len(rows)} 处编译不过，剩下 {len(rows)} 个变异体")
    print("抓住   得分    测试")
    alive = []
    for i, (label, _, _) in enumerate(RUNS):
        n = sum(r[4][i] == "抓住" for r in rows)
        print(f"{n:>4}  {100 * n / len(rows):5.1f} %  {label}")
        alive += [f"{label}：第 {r[1]} 行  {r[2]}" + ("　（读出 0 个）" if r[4][i] == "空跑" else "") for r in rows if r[4][i] != "抓住"]
    for i, (label, _, _) in enumerate(RUNS):
        idle, passed = sum(r[4][i] == "空跑" for r in rows), sum(r[4][i] != "抓住" for r in rows)
        if idle:
            print(f"{label} 放过的 {passed} 个里，有 {idle} 个从头到尾一个数都没有读出来")
    left = [r for r in rows if r[4][-1] != "抓住"]
    print(f"最后一种放过了 {len(left)} 个，交给求解器判断：")
    for r in left:
        verdict = judge(r[0], r[3])
        alive.append(f"{verdict}：第 {r[1]} 行  {r[2]}")
        print(f"  {verdict}　第 {r[1]} 行  {r[2]}")
    (WORK / "alive.txt").write_text("\n".join(alive) + "\n", encoding="utf-8")
    print("PASS  mutate：打分完成，放过的名单在 build/mut/alive.txt")


if __name__ == "__main__":
    main()
