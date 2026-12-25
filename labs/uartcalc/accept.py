#!/usr/bin/env python3
"""串口计算器的总验收：生成算式，让设计在串口上回答，和 Python 算的逐条比，按需求出报告。

    python3 accept.py [选项] 设计文件...
        --sim icarus     不用 Verilator，改用 Icarus（慢，题量减到五分之一）
        --seed 7         换一批随机的算式
        --only R3,R9     只验收这几条
        --top tb_level   换一个测试台顶层，它打印的东西原样显示
        --worst 3000     另一个实验：发送方快 1%，一口气送 3000 个 +=（问和答一样长）
        --ask "12*34="   只问这几条，波形写到 build/try.vcd
        --log 目录       留下送进去的和收到的（默认 build/accept）
"""
from __future__ import annotations

import argparse
import random
import subprocess
import sys
import time
from pathlib import Path

from model import LIMIT, answer

HERE = Path(__file__).resolve().parent
PARTS = ["tb/tb_line.sv"]


# ── 出题 ────────────────────────────────────────────────────────────────────
def num(r: random.Random) -> int:
    """各种位数都要有，两头的数多给一些。"""
    k = r.random()
    return r.choice([0, 1, 9, 10, 99, 100, 65535, 65534, 32768, 1000]) if k < .15 else r.randrange(10 ** r.randint(1, 4)) if k < .7 else r.randint(0, LIMIT)


def spaced(r: random.Random, s: str) -> str:
    """在随便什么地方插进空格、回车、换行，数字前面多写几个 0。"""
    out = "".join(r.choice(["", "", " ", "\r\n", "  "]) + c for c in s) + r.choice(["", " ", "\n"])
    return out


def nonsense(r: random.Random) -> str:
    a, b, c = num(r), num(r), num(r)
    op = lambda: r.choice("+-*/")
    return r.choice([f"{a}{op()}", f"{op()}{b}", f"{a}", f"{a}{op()}{op()}{b}", f"{a}{op()}{b}{op()}{c}", f"-{a}+{b}", f"{a}x{b}", f"{a}.5+{b}",
                     f"({a}+{b})", f"{a}{op()}{b}h", op(), f"{a}{op()}-{b}", f"{a}%{b}", "hello", f"{a}^2", f"{a}+{b}{chr(r.randrange(128, 256))}"])


def toobig(r: random.Random) -> str:
    big = r.choice([65536, 65537, 70000, 99999, 131072, 655360, 4294967296, 4294967301, r.randrange(65536, 10 ** 6), r.randrange(10 ** 9, 10 ** 12)])
    a, b = (big, num(r)) if r.random() < .5 else (num(r), big)
    return f"{a}{r.choice('+-*/')}{b}"


def ordinary(r: random.Random, op: str) -> str:
    a, b = num(r), num(r)
    if op == "/":
        b = b or r.randint(1, 99)
        if r.random() < .4:                     # 除数小一些，商才有意思
            b = r.randint(1, 50)
    return f"{a}{op}{b}"


def mixed(r: random.Random) -> str:
    k = r.random()
    if k < .72:
        return ordinary(r, r.choice("+-*/"))
    return nonsense(r) if k < .82 else toobig(r) if k < .88 else f"{num(r)}/0" if k < .92 else spaced(r, ordinary(r, r.choice("+-*/"))) if k < .97 else ""


FIRST = {"R1": ["1+2", "9+9", "65535+65535"], "R2": ["7-3", "3-7", "5-5", "0-65535"], "R3": ["12*34", "65535*65535", "0*9"], "R4": ["7/2", "2/7", "65535/1"],
         "R5": [" 1 + 2 ", "007+003", "", "\r\n", "1 0*1 0"], "R6": ["5+", "+", "1+2+3", "-5+3", "12a+1"], "R7": ["65536+1", "1+65536", "4294967297*1"], "R8": ["5/0", "0/0", "7/000"],
         "R9": ["1+2", "9*9", " ", "7-9"], "R10": ["9*9", "+", "65535*65535", "", "1+1"]}
SAY = {"R1": "加法", "R2": "减法，负数带负号", "R3": "乘法，积有 32 位", "R4": "除法，只要整数商", "R5": "空白不算数，空的算式不回答", "R6": "看不懂的回答 ?", "R7": "超过 65535 的回答 !",
       "R8": "除以 0 的回答 /", "R9": "有字节没收好，那一条回答 ?", "R10": "全速：一个字节紧挨一个字节", "R11": "两边的时钟差 1%，也是全速"}
COUNT = {"R1": 300, "R2": 300, "R3": 300, "R4": 300, "R5": 300, "R6": 300, "R7": 150, "R8": 60, "R9": 150, "R10": 3000, "R11": 1000}


def questions(req: str, n: int, r: random.Random) -> list[str]:
    make = {"R1": lambda: ordinary(r, "+"), "R2": lambda: ordinary(r, "-"), "R3": lambda: ordinary(r, "*"), "R4": lambda: ordinary(r, "/"),
            "R5": lambda: spaced(r, r.choice(["", "00", "0"]) + ordinary(r, r.choice("+-*/"))) if r.random() < .85 else r.choice(["", " ", "\r\n", "\n"]),
            "R6": lambda: nonsense(r), "R7": lambda: toobig(r), "R8": lambda: f"{num(r)}/{'0' * r.randint(1, 3)}", "R9": lambda: ordinary(r, r.choice("+-*/")),
            "R10": lambda: mixed(r), "R11": lambda: mixed(r)}[req]
    first = FIRST.get(req, [])
    return (first + [make() for _ in range(n)])[:n]


# ── 送进去，收回来 ──────────────────────────────────────────────────────────
class Sim:
    def __init__(self, files: list[str], kind: str, log: Path, top: str = "tb_line"):
        self.kind, self.log, self.top = kind, log, top
        parts = PARTS + ([f"tb/{top}.sv"] if top != "tb_line" else [])
        log.mkdir(parents=True, exist_ok=True)
        if kind == "icarus":
            cmd = ["iverilog", "-g2012", "-s", top, "-o", str(log / "line.vvp"), *files, *parts]
            self.exe = ["vvp", "-n", str(log / "line.vvp")]
        else:
            cmd = ["verilator", "--binary", "--timing", "-Wno-fatal", "-Wno-lint", "-Wno-style", "-O3", "--quiet", "--top-module", top, "-Mdir", str(log / "v"), "-o", "sim", *files, *parts]
            self.exe = [str(log / "v" / "sim")]
        r = subprocess.run(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if r.returncode:
            text = [t for t in r.stdout.decode("utf-8", "replace").split("\n") if "sorry: constant selects" not in t]
            sys.exit("\n".join(text[-25:]) + "\nFAIL  uartcalc：编译没有通过")

    def run(self, name: str, lines: list[str], fast: int = 0, *more: str) -> list[str]:
        ask, got = self.log / f"{name}.ask", self.log / f"{name}.got"
        ask.write_text("\n".join(lines) + "\n")
        got.unlink(missing_ok=True)
        r = subprocess.run([*self.exe, f"+ask={ask}", f"+got={got}", f"+fast={fast}", *more], cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1800)
        if self.top != "tb_line":
            print("".join(t + "\n" for t in r.stdout.decode("utf-8", "replace").split("\n") if t.startswith("水位")), end="")
        return got.read_text().split() if got.exists() else []


def text_of(tokens: list[str]) -> str:
    return "".join("⍰" if t[0] == "E" or "x" in t else chr(int(t, 16)) for t in tokens)


def show(s: str | None) -> str:
    """把回答写成看得见的样子。"""
    if not s:
        return "没有回答"
    s = s if len(s) < 24 else s[:20] + "…"
    return "`" + "".join("⏎" if c == "\n" else c if " " <= c <= "~" or c == "⍰" else f"\\x{ord(c):02x}" for c in s) + "`"


def ask_show(s: str, hit: int = -1) -> str:
    return "`" + "".join("▯" if i == hit else {"\r": "\\r", "\n": "\\n"}.get(c, c if " " <= c <= "~" else f"\\x{ord(c):02x}") for i, c in enumerate(s)) + "=`"


def one_by_one(sim: Sim, req: str, qs: list[str], r: random.Random) -> tuple[int, str]:
    """问一条，等回答完了再问下一条：每条回答都对得上是谁的。"""
    lines, want, name = [], [], []
    for k, q in enumerate(qs):
        hit = r.randrange(len(q)) if req == "R9" and q and k % 2 == 0 else -1       # 坏掉第几个字节；下一条要恢复正常
        for i, c in enumerate(q):
            lines.append(f"{1 if i == hit else 0} {ord(c):x}")
            if i == hit:
                lines.append("3 14")                    # 坏字节之后线上要安静一会儿，接收器才找得到下一个起始位
        lines += ["0 3d", "2 0"]
        want.append(answer(q, broken=hit >= 0) or "")
        name.append(ask_show(q, hit))
    toks, parts = sim.run(req, lines), [[]]
    for t in toks:
        if t == "W":
            parts.append([])
        else:
            parts[-1].append(t)
    bad, first = 0, ""
    for q, w, p in zip(name, want, parts + [[]] * len(qs)):
        g = text_of(p)
        if g != w:
            bad += 1
            first = first or f"{q} 应当{'回答 ' + show(w) if w else '不回答'}，现在{'回答 ' + show(g) if g else '没有回答'}"
    return bad, first


def flat_out(sim: Sim, req: str, qs: list[str], fast: int) -> tuple[int, str]:
    """一个字节紧挨一个字节，中间不停。回答按次序一行一行地对。"""
    lines = [f"0 {ord(c):x}" for q in qs for c in q + "="]
    pairs = [(q, w) for q in qs if (w := answer(q))]
    got = text_of([t for t in sim.run(req, lines, fast) if t != "W"]).split("\n")
    got = [g + "\n" for g in got[:-1]] + ([got[-1]] if got[-1] else [])
    for i, (q, w) in enumerate(pairs):
        g = got[i] if i < len(got) else ""
        if g != w:
            tail = f"（应当有 {len(pairs)} 行回答，收到 {len(got)} 行）" if len(got) != len(pairs) else ""
            return len(pairs) - i, f"{f'前 {i} 条都对，' if i else ''}第 {i + 1} 条 {ask_show(q)} 应当回答 {show(w)}，现在{'回答 ' + show(g) if g else '没有回答'}{tail}"
    return (0, "") if len(got) == len(pairs) else (len(got) - len(pairs), f"多回答了 {len(got) - len(pairs)} 行")


def pad(s: str, n: int) -> str:
    return s + " " * (n - sum(2 if ord(c) > 0x2E7F else 1 for c in s))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--sim", default="verilator", choices=["verilator", "icarus"])
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--only", default="")
    ap.add_argument("--log", default="build/accept")
    ap.add_argument("--top", default="tb_line")
    ap.add_argument("--worst", type=int, default=0)
    ap.add_argument("--ask", default="")
    o = ap.parse_args()
    t0 = time.time()
    sim = Sim(o.files, o.sim, HERE / o.log, o.top)
    if o.ask:
        qs = o.ask.split("=")[:-1]
        toks = sim.run("try", [x for q in qs for x in [f"0 {ord(c):x}" for c in q + "="] + ["2 0"]], 0, "+vcd")
        for q, g in zip(qs, "".join("\0" if t == "W" else text_of([t]) for t in toks).split("\0")):
            w = answer(q) or ""
            print(f"  {'对' if g == w else '错'}  {ask_show(q)}  应当{'回答 ' + show(w) if w else '不回答'}，现在{'回答 ' + show(g) if g else '没有回答'}")
        return 0
    if o.worst:
        for n in (o.worst // 3, o.worst):
            toks = sim.run("worst", ["0 2b", "0 3d"] * n, 10)
            back = sum(t == "0a" for t in toks)
            print(f"  发送方快 1%，一口气送 {n} 个 +=：回来 {back} 个回答" + ("，一个不少" if back == n else f"，少了 {n - back} 个"))
        return 0
    chosen = [q for q in SAY if not o.only or q in o.only.split(",")]
    passed = total = 0
    for req in chosen:
        r = random.Random(f"{o.seed}/{req}")
        n = COUNT[req] // (5 if o.sim == "icarus" else 1)
        qs = questions(req, n, r)
        if req == "R10":
            bad, why = flat_out(sim, req, qs, 0)
        elif req == "R11":
            half = len(qs) // 2
            b1, w1 = flat_out(sim, req, qs[:half], 10)
            b2, w2 = flat_out(sim, req, qs[half:], -10)
            bad, why = b1 + b2, ("发送方快 1%：" + w1) if w1 else ("发送方慢 1%：" + w2) if w2 else ""
        else:
            bad, why = one_by_one(sim, req, qs, r)
        passed += not bad
        total += len(qs)
        print(f"  {req:<4}{pad(SAY[req], 28)}{len(qs):5} 条   " + ("通过" if not bad else f"错 {bad} 条。{why}"), flush=True)
    if passed < len(chosen):
        print(f"FAIL  uartcalc：通过了 {passed} 条需求，还差 {len(chosen) - passed} 条")
        return 1
    print(f"PASS  uartcalc：{passed} 条需求全部通过，{total} 条算式和 Python 算的一样")
    print(f"      用时 {time.time() - t0:.0f} s", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
