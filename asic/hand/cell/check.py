#!/usr/bin/env python3
"""这个目录的自检（make check 调用）：不用版图工具的全部内容，加上每样检查“要能失败”的那一半。"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
PY = [sys.executable, "-B"]
bad = 0


def say(good: bool, what: str, more: str = "") -> None:
    global bad
    bad += not good
    print(f"{'PASS' if good else 'FAIL'}  {what}" + ("" if good else f"：{more}"), flush=True)


def run(what: str, cmd: list[str], want: str, ok: bool = True) -> None:
    """ok=False：这条命令应当失败，并且说出 want。"""
    r = subprocess.run([*PY, *cmd], cwd=HERE, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    say((r.returncode == 0) == ok and re.search(want, r.stdout, re.M) is not None, what, f"返回 {r.returncode}\n" + r.stdout.strip()[-600:])


import cells  # noqa: E402
import klay  # noqa: E402
import rules  # noqa: E402
import stick  # noqa: E402

for n in [k for k in cells.CELLS if (cells.LAYOUTS / f"{k}.txt").exists()]:
    c = cells.load(n)
    f, r = cells.function(c), rules.check(c)
    say(not f and not r, f"{n}：{'是想要的电路，' if c.kind in ('nand2', 'fan', 'gate') else ''}常用的规则合格，没有断线和短路", "；".join((f + r)[:4]))
wrong = cells.read((HERE / "bugs/o31ai_wrong.txt").read_text(encoding="utf-8"), "hand__o31ai_1", cells.CELLS["hand__o31ai_1"])
wrong.kind = "gate"
say(not rules.check(wrong) and len(cells.function(wrong)) == 7, "画错过的那个 o31ai：规则全合格，开关模型说它有 7 种输入不对", f"{rules.check(wrong)} {cells.function(wrong)}")
have = [k for k in cells.CELLS if (cells.LAYOUTS / f"{k}.txt").exists()]
stick.OLD_NPC = True
hit = {n: [x for x in rules.check(cells.load(n)) if "npc" in x] for n in have}
stick.OLD_NPC = False
say(all(hit.values()), f"把 npc 照第一版画错：{len(have)} 个单元，自己的规则检查个个都查得出来", str([n for n, x in hit.items() if not x]))
c = cells.load("hand__fan_1")
c.npc = lambda cuts: [(0, 975, c.width, 1345), (c.width - 605, 755, c.width - 235, 1705)]
say(any("没有画到边" in x for x in rules.check(c)), "npc 停在离边 0.235 µm 的地方，邻居一来就太近：查得出来")
if klay.have():
    run("工艺库的两份 KLayout 规则文件：自己的单元和库里的对照都是 0 条", ["klay.py"], r"^PASS  对照：库里的 6 个单元，6 个一处也没有报[\s\S]*^PASS  hand__o31ai_1")
    run("把 npc 照第一版画错，KLayout 个个都查得出来", ["klay.py", "--old"], "^PASS  故意照第一版画错的 7 个单元，查出来 7 个")
else:
    print("----  没有装版图工具，KLayout 那两项跳过；录下来的结果：make rec W=klayout")
run("棍棒图、种子都存着：与非门重新布线一次，布得通", ["cells.py", "draw", "hand__nand2_1"], "一模一样|布通了")
run("寄存器堆：证明和 RTL 一样", ["rf_check.py", "formal"], "^PASS  归纳法成立")
run("寄存器堆：仿真 4000 个周期", ["rf_check.py", "sim", "--cycles", "4000"], "^PASS")
run("没有问到的 bank 停着的那一版：证明", ["rf_check.py", "formal", "--park"], "^PASS  归纳法成立")
run("没有问到的 bank 停着的那一版：仿真 2000 个周期", ["rf_check.py", "sim", "--park", "--cycles", "2000"], "^PASS")
run("对手那一份：仿真 2000 个周期", ["rf_check.py", "sim", "--lib", "--cycles", "2000"], "^PASS")
for bug in ("select", "strobe", "data", "x0", "bank"):
    run(f"故意弄坏（{bug}），证明不通过", ["rf_check.py", "formal", "--bug", bug], "^FAIL  找到反例", ok=False)
    run(f"故意弄坏（{bug}），仿真能发现", ["rf_check.py", "sim", "--cycles", "600", "--bug", bug], r"^FAIL  \d+ 个周期里有 \d+ 个不同", ok=False)
run("输入在 clk 低的时候也会动：证明不通过，这个前提是真的要紧", ["rf_check.py", "formal", "--move"], "^FAIL  找到反例", ok=False)
run("画错过的 o31ai：make truth 说它不对", ["cells.py", "truth", "bugs/o31ai_wrong.txt", "hand__o31ai_1"], "^FAIL  开关模型：7 种输入不对", ok=False)

# iverilog 的返回值是错误的个数，只有 8 位：正好 256 个错就返回 0。这时必须停下来，不能去跑上一次编译出来的旧程序。少 255 个模块，是 256 个错（顶层自己还算一个）
import rf_check  # noqa: E402

d = rf_check.B / "sim_trap"
d.mkdir(parents=True, exist_ok=True)
(d / "tb.vvp").write_text("old", encoding="utf-8")
(d / "bad.v").write_text("module rf_hand (input clk, we, input [4:0] waddr, input [31:0] wdata, input [4:0] raddr1, output [31:0] rdata1, input [4:0] raddr2, output [31:0] rdata2);\n"
                         + "".join(f"    nothing_{k} u{k} ();\n" for k in range(255)) + "endmodule\n", encoding="utf-8")
code = subprocess.run(["iverilog", "-g2012", "-o", "x.vvp", "bad.v"], cwd=d, env=rf_check.tool_env(), capture_output=True).returncode
say(code == 0 and not (d / "x.vvp").exists(), "样品没有做错：编译失败，返回值却是 0", f"返回值 {code}")
keep, rf_check.models = rf_check.models, lambda net, out, corner="tt": out.write_text("", encoding="utf-8")
try:
    rf_check.simulate(d / "bad.v", "trap", cycles=10)
    say(False, "256 个编译错误，返回值是 0：没有当成编译成功", "照样跑了仿真")
except SystemExit as e:
    say("iverilog" in str(e), "256 个编译错误，返回值是 0：没有当成编译成功", str(e)[:300])
rf_check.models = keep
for bug in ("carry", "half", "pp"):
    run(f"乘法器故意弄坏（{bug}），两种都能发现", ["mul.py", "--bug", bug], r"FAIL  fa_1 .*应当是[\s\S]*FAIL  own .*应当是", ok=False)
run("乘法器的加法树里没有白放的加法器", ["mul_tree.py", "waste", "--one"], r"^PASS  库里的 fa_1[\s\S]*^PASS  自己画的")
run("故意放两个白费的加法器，两种树里都查得出来", ["mul_tree.py", "waste", "--one", "--bug"], r"^FAIL  库里的 fa_1.*2 处白费[\s\S]*^FAIL  自己画的.*2 处白费", ok=False)
for e in ("stick", "mend", "edge", "ripple"):
    run(f"练习 {e}：骨架不能过", ["grader.py", e, "ex"], "^FAIL", ok=False)
if (HERE / "rec").exists():
    run("录下来的结果和现在的源文件对得上", ["runs.py", "check"], "PASS")
print("CHECK PASS：asic/hand/cell" if not bad else f"FAIL  {bad} 项不对")
sys.exit(bool(bad))
