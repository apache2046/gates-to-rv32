#!/usr/bin/env python3
"""几十种断言写法 × 几千段随机波形：Verilator 的结论和参考模型（sva_ref.py）逐拍对账。

    python3 -B sva_fuzz.py                  全部写法，写 sva_forms.txt
    python3 -B sva_fuzz.py --trials 500     少跑一些
    python3 -B sva_fuzz.py --only goto      只跑名字里有这个词的
    python3 -B sva_fuzz.py --check          重跑，每种写法的结论要和 sva_forms.txt 里的相同（不重写它）

features/a_*.sv 每个只用一小段手工挑的波形，好读，但是挑得不巧就碰不到工具的毛病。这里反过来：波形由随机数产生，
每段 16 拍，两边都要回答“第几拍报告失败”，差一拍也算不同。不同的，再从中挑出 1 最少的一段当反例打印出来。
"""
from __future__ import annotations

import argparse
import random
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from env import tool_env  # noqa: E402
from sva_ref import (INF, And, B, Cat, First, Intersect, Or, Rep, Wait, check_seq, fell, goto, matches, neg, nonconsec, rep,  # noqa: E402
                     rose, throughout, true, until, within)

N = 16


# ── 每种写法：名字、SystemVerilog 原文、参考模型。模型返回“哪几拍报告失败（或命中）” ────────────

def fails(ante, cons, gap=0, negate=False, at=0):
    """每个起点最多失败一次，记它失败的那一拍（at：结论比 cons 算出来的那一拍晚几拍才下得了）"""
    out = []
    for t0 in range(N):
        ends, _ = matches(ante, t0, N)
        bad = []
        for e in ends:
            if e + gap < N:
                verdict, when = check_seq(cons, e + gap, N)
                if verdict == ("成立" if negate else "失败"):
                    bad.append(when)
        if bad and min(bad) + at < N:
            out.append(min(bad) + at)
    return out


def hits(seq, every=False):
    out = []
    for t0 in range(N):
        ends = matches(seq, t0, N)[0]
        out += ends if every else ends[:1]
    return out


def past(f, n): return lambda t: t >= n and f(t - n)


T = B(true)
FORMS = [
    # 蕴含和延迟
    ("overlap", "a |-> b", lambda a, b, c, d: fails(B(a), B(b))),
    ("nonoverlap", "a |=> b", lambda a, b, c, d: fails(B(a), B(b), 1)),
    ("delay", "a |-> ##2 b", lambda a, b, c, d: fails(B(a), Wait(2, 2, B(b)))),
    ("delay_range", "a |-> ##[1:3] b", lambda a, b, c, d: fails(B(a), Wait(1, 3, B(b)))),
    ("delay_range0", "a |-> ##[0:2] b", lambda a, b, c, d: fails(B(a), Wait(0, 2, B(b)))),
    ("steps3", "a |-> ##1 b ##1 c", lambda a, b, c, d: fails(B(a), Wait(1, 1, Cat(B(b), 1, 1, B(c))))),
    ("range_then", "a |-> ##[1:3] b ##1 c", lambda a, b, c, d: fails(B(a), Wait(1, 3, Cat(B(b), 1, 1, B(c))))),
    ("ante2", "a ##1 b |-> c", lambda a, b, c, d: fails(Cat(B(a), 1, 1, B(b)), B(c))),
    ("ante3", "a ##1 b ##1 c |=> d", lambda a, b, c, d: fails(Cat(B(a), 1, 1, Cat(B(b), 1, 1, B(c))), B(d), 1)),
    ("ante_range", "a ##[1:3] b |-> c", lambda a, b, c, d: fails(Cat(B(a), 1, 3, B(b)), B(c))),
    ("ante_range_next", "a ##[1:2] b |=> c", lambda a, b, c, d: fails(Cat(B(a), 1, 2, B(b)), B(c), 1)),
    ("first_match", "first_match(a ##[1:3] b) |-> c", lambda a, b, c, d: fails(First(frozenset({Cat(B(a), 1, 3, B(b))})), B(c))),
    # 重复
    ("repeat", "$rose(a) |-> a[*3]", lambda a, b, c, d: fails(B(rose(a)), rep(B(a), 3, 3))),
    ("repeat_next", "a |=> b[*2] ##1 c", lambda a, b, c, d: fails(B(a), Cat(rep(B(b), 2, 2), 1, 1, B(c)), 1)),
    ("repeat_range_end", "a |=> b[*1:3]", lambda a, b, c, d: fails(B(a), rep(B(b), 1, 3), 1)),
    ("repeat_range", "$rose(a) |-> a[*2:3] ##1 !a", lambda a, b, c, d: fails(B(rose(a)), Cat(rep(B(a), 2, 3), 1, 1, B(neg(a))))),
    ("repeat_ante", "a[*3] |=> b", lambda a, b, c, d: fails(rep(B(a), 3, 3), B(b), 1)),
    ("repeat_ante_range", "a[*2:3] |=> b", lambda a, b, c, d: fails(rep(B(a), 2, 3), B(b), 1)),
    ("goto_same", "a |-> b[->1] ##1 c", lambda a, b, c, d: fails(B(a), Cat(goto(b, 1), 1, 1, B(c)))),
    ("goto_next", "a |=> b[->1] ##1 c", lambda a, b, c, d: fails(B(a), Cat(goto(b, 1), 1, 1, B(c)), 1)),
    ("goto2", "a |=> b[->2] ##1 c", lambda a, b, c, d: fails(B(a), Cat(goto(b, 2), 1, 1, B(c)), 1)),
    ("goto_ante", "a ##1 b[->1] |=> c", lambda a, b, c, d: fails(Cat(B(a), 1, 1, goto(b, 1)), B(c), 1)),
    ("nonconsec", "a |=> b [=2] ##1 c", lambda a, b, c, d: fails(B(a), Cat(nonconsec(b, 2), 1, 1, B(c)), 1)),
    # 组合
    ("not2", "not (a ##1 b)", lambda a, b, c, d: fails(T, Cat(B(a), 1, 1, B(b)), negate=True)),
    ("not3", "not (a ##1 b ##1 c)", lambda a, b, c, d: fails(T, Cat(B(a), 1, 1, Cat(B(b), 1, 1, B(c))), negate=True)),
    ("not_range", "not (a ##[1:3] b)", lambda a, b, c, d: fails(T, Cat(B(a), 1, 3, B(b)), negate=True)),
    ("imp_not2", "a |=> not (b ##1 c)", lambda a, b, c, d: fails(B(a), Cat(B(b), 1, 1, B(c)), 1, negate=True)),
    ("not_repeat", "not (a[*3])", lambda a, b, c, d: fails(T, rep(B(a), 3, 3), negate=True)),
    ("imp_not3", "a |=> not (b ##1 c ##1 d)", lambda a, b, c, d: fails(B(a), Cat(B(b), 1, 1, Cat(B(c), 1, 1, B(d))), 1, negate=True)),
    ("or_one", "a |=> b or c", lambda a, b, c, d: fails(B(a), Or(B(b), B(c)), 1)),
    ("and_one", "a |=> b and c", lambda a, b, c, d: fails(B(a), And(B(b), B(c)), 1)),
    ("or_ante", "(a ##1 b) or (b ##1 a) |-> c", lambda a, b, c, d: fails(Or(Cat(B(a), 1, 1, B(b)), Cat(B(b), 1, 1, B(a))), B(c))),
    ("prop_and", "(a |=> b) and (c |=> d)",
     lambda a, b, c, d: fails(T, B(lambda t: not ((a(t) and t + 1 < N and not b(t + 1)) or (c(t) and t + 1 < N and not d(t + 1)))), at=1)),
    ("or_equal", "a |=> (b ##1 c) or (c ##1 b)", lambda a, b, c, d: fails(B(a), Or(Cat(B(b), 1, 1, B(c)), Cat(B(c), 1, 1, B(b))), 1)),
    ("or_unequal", "a |-> (##1 b) or (##3 c)", lambda a, b, c, d: fails(B(a), Or(Wait(1, 1, B(b)), Wait(3, 3, B(c))))),
    ("and_equal", "a |=> (b ##1 c) and (d ##1 b)", lambda a, b, c, d: fails(B(a), And(Cat(B(b), 1, 1, B(c)), Cat(B(d), 1, 1, B(b))), 1)),
    ("and_unequal", "a |-> (##1 b) and (##3 c)", lambda a, b, c, d: fails(B(a), And(Wait(1, 1, B(b)), Wait(3, 3, B(c))))),
    ("intersect_equal", "a |=> (b ##2 c) intersect (1 ##1 d ##1 1)",
     lambda a, b, c, d: fails(B(a), Intersect(Cat(B(b), 2, 2, B(c)), Cat(T, 1, 1, Cat(B(d), 1, 1, T))), 1)),
    ("intersect_range", "a |-> (b[*1:5] ##1 c) intersect (1 ##3 1)",
     lambda a, b, c, d: fails(B(a), Intersect(Cat(rep(B(b), 1, 5), 1, 1, B(c)), Cat(T, 3, 3, T)))),
    ("throughout_goto", "$rose(a) |-> a throughout b[->1]", lambda a, b, c, d: fails(B(rose(a)), throughout(a, goto(b, 1)))),
    ("throughout_delay", "a |-> b throughout (##3 c)", lambda a, b, c, d: fails(B(a), throughout(b, Wait(3, 3, B(c))))),
    ("throughout_range", "a |-> b throughout (##[1:3] c)", lambda a, b, c, d: fails(B(a), throughout(b, Wait(1, 3, B(c))))),
    ("within", "a |-> (b ##1 c) within (1[*4])", lambda a, b, c, d: fails(B(a), within(Cat(B(b), 1, 1, B(c)), rep(T, 4, 4)))),
    ("until", "a |-> b until c", lambda a, b, c, d: fails(B(a), until(b, c))),
    ("until_with", "a |-> b until_with c", lambda a, b, c, d: fails(B(a), Cat(Rep(B(b), 1), 0, 0, B(c)))),
    ("if_else", "a |=> if (b) ##1 c else ##1 d", lambda a, b, c, d: fails(B(a), Wait(1, 1, B(lambda t: c(t) if b(t - 1) else d(t))), 1)),
    ("nexttime", "a |-> nexttime b", lambda a, b, c, d: fails(B(a), Wait(1, 1, B(b)))),
    # 采样值函数
    ("rose_fell", "$rose(a) |-> $fell(b)", lambda a, b, c, d: fails(B(rose(a)), B(fell(b)))),
    ("stable", "a |=> $stable(b)", lambda a, b, c, d: fails(B(a), B(lambda t: b(t) == b(t - 1)), 1)),
    ("past", "a |-> $past(b)", lambda a, b, c, d: fails(B(a), B(past(b, 1)))),
    ("past2", "a |-> $past(b, 2) || c", lambda a, b, c, d: fails(B(a), B(lambda t: past(b, 2)(t) or c(t)))),
    # 覆盖：数命中
    ("cover_prop", "C a ##[1:2] b", lambda a, b, c, d: hits(Cat(B(a), 1, 2, B(b)))),
    ("cover_prop3", "C a ##1 b[*2] ##1 c", lambda a, b, c, d: hits(Cat(B(a), 1, 1, Cat(rep(B(b), 2, 2), 1, 1, B(c))))),
    ("cover_seq", "S a ##[1:2] b", lambda a, b, c, d: hits(Cat(B(a), 1, 2, B(b)), every=True)),
]


# ── 波形、测试台、对账 ──────────────────────────────────────────────────────────

def waves(trials: int, seed: int, idle: int = 0) -> list[list[str]]:
    """每段四个信号，各 N 拍。第 0 拍全是 0，$rose 和 $past 的起点才没有歧义；idle：最后几拍也全是 0"""
    rnd = random.Random(seed)
    out = []
    for _ in range(trials):
        out.append(["0" + "".join("1" if rnd.random() < p else "0" for _ in range(N - 1 - idle)) + "0" * idle
                    for p in (rnd.choice((0.15, 0.3, 0.5, 0.75)) for _ in range(4))])
    return out


def bench(forms, ws, dis="disable iff (rst) ") -> str:
    rows, span = [], N + 1
    for w in ws:
        rows += ["".join(s[k] for s in reversed(w)) for k in range(N)] + ["0000"]                # 每段之后空一拍，给 rst 用
    (HERE / "build/fuzz.mem").write_text("\n".join(rows) + "\n", encoding="utf-8")
    props = []
    for i, (name, text, _) in enumerate(forms):
        kind, body = ("cover property", text[2:]) if text.startswith("C ") else ("cover sequence", text[2:]) if text.startswith("S ") else ("assert property", text)
        els = "" if kind != "assert property" else "else "
        props.append(f"    p{i}: {kind} (@(posedge clk) {dis}{body}) {els}if (k < {N}) begin m[{i}][k] = 1'b1; n[{i}]++; end")
    return f"""module tb;
    localparam int T = {len(ws)}, M = {len(forms)};
    logic        clk = 1'b0, rst = 1'b0, a, b, c, d;
    logic [3:0]  mem [T * {span} + 40];
    int          x = 0, k = 0;
    logic [{N - 1}:0] m [M];
    int          n [M];
    always #5 clk = ~clk;
    initial $readmemb("build/fuzz.mem", mem);
    initial for (int i = 0; i < M; i++) begin m[i] = '0; n[i] = 0; end
    assign {{d, c, b, a}} = mem[x];
    always @(posedge clk) x <= x + 1;
    always @(negedge clk) begin                                  // x 是下一个上升沿要采的那一行
        k = x % {span};
        if (k == 0) rst = 1'b0;
        if (k == {N}) begin                                       // 一段结束：打印，清零；rst 盖住下一个上升沿，没有结论的都作废
            rst = 1'b1;
            for (int i = 0; i < M; i++) begin $write("%h %0d ", m[i], n[i]); m[i] = '0; n[i] = 0; end
            $write("\\n");
            if (x / {span} == T - 1) $finish;
        end
    end
{chr(10).join(props)}
endmodule
"""


def compile_run(forms, ws, dis) -> tuple[list[list[tuple[int, int]]] | None, str]:
    (HERE / "build").mkdir(exist_ok=True)
    (HERE / "build/fuzz.sv").write_text(bench(forms, ws, dis), encoding="utf-8")
    cmd = ["verilator", "--binary", "--timing", "--assert", "--coverage-user", "-j", "4", "-Wno-fatal", "-Wno-lint", "--quiet", "-CFLAGS", "-O0", "--top-module", "tb",
           "-Mdir", "build/fuzz", "-o", "sim", "build/fuzz.sv"]
    r = subprocess.run(cmd, cwd=HERE, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode:
        return None, r.stdout
    r = subprocess.run(["build/fuzz/sim", "+verilator+quiet", "+verilator+coverage+file+build/fuzz/cov.dat"], cwd=HERE, env=tool_env(), stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True)
    out = []
    for line in r.stdout.splitlines():
        w = line.split()
        if len(w) == 2 * len(forms):
            out.append([(int(w[2 * i], 16), int(w[2 * i + 1])) for i in range(len(forms))])
    return out, r.stdout[-500:]


def supported(forms):
    """先逐个试编译，把工具明确拒绝的挑出来"""
    ok, no = [], []
    for f in forms:
        (HERE / "build").mkdir(exist_ok=True)
        (HERE / "build/fuzz_one.sv").write_text(bench([f], waves(1, 0)), encoding="utf-8")
        r = subprocess.run(["verilator", "--lint-only", "--timing", "--assert", "--coverage-user", "-Wno-fatal", "-Wno-lint", "--quiet", "--top-module", "tb", "build/fuzz_one.sv"],
                           cwd=HERE, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if r.returncode:
            err = next((t for t in r.stdout.splitlines() if "%Error" in t), "")
            no.append((f, err.split(": ", 2)[-1][:90]))
        else:
            ok.append(f)
    return ok, no


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trials", type=int, default=3000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--only", default="")
    ap.add_argument("--no-disable", action="store_true", help="断言里不写 disable iff，段与段之间靠 8 拍空闲隔开（会一直等下去的写法不参加）")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    chosen = [f for f in FORMS if a.only in f[0]]
    idle = 0
    if a.no_disable:                                             # 排除“也许是 disable iff 惹的祸”
        global N
        N, idle = 24, 8
        chosen = [f for f in chosen if not any(k in f[0] for k in ("goto", "until", "nonconsec"))]
    forms, rejected = supported(chosen)
    ws = waves(a.trials, a.seed, idle)
    got, log = compile_run(forms, ws, "" if a.no_disable else "disable iff (rst) ")
    if got is None or len(got) != a.trials:
        print(log[-1500:])
        print(f"FAIL  没有跑完：{0 if got is None else len(got)} / {a.trials} 段")
        return 1
    ver = subprocess.run(["verilator", "--version"], env=tool_env(), stdout=subprocess.PIPE, text=True).stdout.strip()
    out = [f"断言写法 × {a.trials} 段随机波形（每段 {N} 拍{'，不写 disable iff' if a.no_disable else ''}）：{ver} 和参考模型 sva_ref.py 逐拍对账", ""]
    wrong = 0
    for i, (name, text, model) in enumerate(forms):
        miss = extra = merged = busy = 0
        worst = None
        for w, row in zip(ws, got):
            want = model(*[(lambda s: lambda t: 0 <= t < N and s[t] == "1")(s) for s in w])
            mask, count = row[i]
            wmask = sum(1 << t for t in set(want))
            busy += bool(want)
            if mask != wmask:
                miss += bool(wmask & ~mask)
                extra += bool(mask & ~wmask)
                used = [s for s, nme in zip(w, "abcd") if nme in text.replace("$rose", "").replace("$fell", "").replace("$stable", "").replace("$past", "")]
                weight = sum(s.count("1") for s in used)
                if worst is None or weight < worst[0]:
                    worst = (weight, w, sorted(set(want)), [t for t in range(N) if mask >> t & 1])
            elif count != len(want):
                merged += 1
        bad = miss or extra
        wrong += bool(bad)
        verdict = "一致" if not bad else f"漏报 {miss} 段，误报 {extra} 段" if miss and extra else f"漏报 {miss} 段" if miss else f"误报 {extra} 段"
        out.append(f"{'WRONG' if bad else 'ok   '} {name:<18}{text:<46}{verdict}" + (f"（另有 {merged} 段：同一拍的几次失败只报一次）" if merged and not bad else "")
                   + f"   {busy} 段里应当有报告")
        if worst:
            sig = "  ".join(f"{nme}={s}" for s, nme in zip(worst[1], "abcd") if nme in text)
            out.append(f"        反例 {sig}   应在第 {worst[2]} 拍报告，实际在第 {worst[3]} 拍")
    for (name, text, _), why in rejected:
        out.append(f"-     {name:<18}{text:<46}不支持：{why}")
    out += ["", f"{len(forms)} 种能编译的写法里，{wrong} 种的结论不对；另有 {len(rejected)} 种不支持"]
    text = "\n".join(out) + "\n"
    if a.check:
        def verdicts(s): return {w[1]: w[0] for w in (x.split() for x in s.splitlines()) if len(w) > 2 and w[0] in ("ok", "WRONG", "-")}
        old, new = verdicts((HERE / "sva_forms.txt").read_text(encoding="utf-8")), verdicts(text)
        diff = [f"  {k}：sva_forms.txt 里是 {old.get(k)}，这次是 {v}" for k, v in new.items() if old.get(k) != v]
        print("\n".join(diff + [f"FAIL  {len(diff)} 种写法的结论变了"]) if diff else f"PASS  {len(new)} 种断言写法 × {a.trials} 段随机波形，结论和 sva_forms.txt 相同")
        return 1 if diff else 0
    if not a.only and not a.no_disable:
        (HERE / "sva_forms.txt").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
