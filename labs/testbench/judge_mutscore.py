"""练习 mutscore 的裁判：把 bucket.sv 自动改坏八十多处，看你的测试台抓得住几处。

    python3 -B judge_mutscore.py ex/mutscore.sv

放过的如果不多，再交给求解器：改了也看不出来的（等价变异体）不算你漏掉。得分要到 95 %。
"""
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from mutlib import limited, mutants

GOAL = 95.0
DESIGN = Path("bucket.sv")
WORK = Path("build/bucket")
SAME = """module same (input logic clk, input logic rst, input logic req);
    logic ga, gb;
    logic [2:0] la, lb;
    good a (.clk(clk), .rst(rst), .req(req), .grant(ga), .level(la));
    bad  b (.clk(clk), .rst(rst), .req(req), .grant(gb), .level(lb));
    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always_comb if (!started) assume (rst);
    always_comb if (started && !rst) begin
        a_grant: assert (ga == gb);
        a_level: assert (la == lb);
    end
endmodule
"""


def passes(no, text, bench):
    """这份设计能不能通过测试台。编译不过返回 None。"""
    d = WORK / f"{no:03d}"
    d.mkdir(parents=True, exist_ok=True)
    (d / DESIGN).write_text(text, encoding="utf-8")
    rc, out = limited(["iverilog", "-g2012", "-s", "tb_bucket", "-o", str(d / "tb.vvp"), str(d / DESIGN), bench], 60)
    if rc:
        if no == 0:
            print(out)
        return None
    rc, out = limited(["vvp", "-n", str(d / "tb.vvp")])
    return rc == 0 and "PASS" in out and "FAIL" not in out


def equivalent(no, text):
    d = WORK / f"{no:03d}"
    for name, source in (("good", DESIGN.read_text(encoding="utf-8")), ("bad", text)):
        (d / f"{name}.sv").write_text(re.sub(r"\bmodule bucket\b", f"module {name}", source), encoding="utf-8")
    (d / "same.sv").write_text(SAME, encoding="utf-8")
    (d / "same.sby").write_text("[options]\nmode prove\nvcd off\naigsmt none\n[engines]\nabc pdr\n[script]\nread -formal good.sv bad.sv same.sv\nprep -top same\n"
                                "[files]\ngood.sv\nbad.sv\nsame.sv\n", encoding="utf-8")
    return "DONE (PASS" in limited(["sby", "-f", "same.sby"], 300, d)[1]


def main():
    bench = sys.argv[1]
    if not passes(0, DESIGN.read_text(encoding="utf-8"), bench):
        print("FAIL  mutscore：正确的 bucket.sv 都没有通过你的测试台")
        return 1
    todo = mutants(DESIGN.read_text(encoding="utf-8"))
    with ThreadPoolExecutor(4) as pool:
        ok = list(pool.map(lambda i: passes(i + 1, todo[i][2], bench), range(len(todo))))
    total = sum(x is not None for x in ok)
    alive = [i for i, x in enumerate(ok) if x]
    print(f"  {total} 个变异体，抓住 {total - len(alive)} 个")
    if len(alive) <= 20:
        with ThreadPoolExecutor(4) as pool:
            same = list(pool.map(lambda i: equivalent(i + 1, todo[i][2]), alive))
        alive = [i for i, s in zip(alive, same) if not s]
        total -= sum(same)
        print(f"  放过的里面有 {sum(same)} 个改了也看不出来，不算")
    score = 100 * (total - len(alive)) / total
    for i in alive[:6]:
        print(f"  漏掉：第 {todo[i][0]} 行  {todo[i][1]}")
    if len(alive) > 6:
        print(f"  …… 还有 {len(alive) - 6} 个")
    print(f"{'PASS' if score >= GOAL else 'FAIL'}  mutscore：得分 {score:.1f} %，要求 {GOAL:.0f} %")
    return 0 if score >= GOAL else 1


if __name__ == "__main__":
    sys.exit(main())
