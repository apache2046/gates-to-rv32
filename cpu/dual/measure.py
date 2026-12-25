#!/usr/bin/env python3
"""书里几张表的数据，全部来自真实的运行（make ipc、make why、make limit、make shift、make tune、make memwall 调用）。
程序是 cpu/bench 里的 C 程序，用 GCC 按 rv32im、-O2 -falign-functions=8 编译，只统计两个记号之间的部分。
函数入口对齐到取指块，是为了让结果只取决于程序自己：不然启动代码多一条指令，后面所有函数一起错位，周期数就变了。

用法：python3 -B measure.py 名字 [--json] [--fresh] [--names sort,crc] [--jobs 2]
  ipc       关掉 1 号槽、取一对走一对、正常，三种配置各要多少个周期
  why       每个空着的槽是因为什么
  limit     用周期模型 model.py 估计：更宽会怎样，去掉某一个限制会怎样
  shift     函数入口不对齐时，整个程序挪动 4 个字节，周期数差多少
  tune      同样的 C 程序，让编译器按不同的处理器排指令
  asm       不仿真：把一小段 C（prog/poly.c）交给编译器，看它按不同的处理器排出什么次序
  memwall   存储器越来越慢时，双发射还剩多少好处
结果记在 build/measure.json，源文件没有变就直接用上次的。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))
import model  # noqa: E402
from env import riscv_prefix, tool_env  # noqa: E402

BENCH = ROOT / "cpu/bench"
NAMES = "coremark dhrystone sort matmul fib list interp crc copy divide".split()
WHYS = [("late", "等取数、乘法的结果"), ("raw", "第二条要用第一条的结果"), ("refill", "改了方向，新指令还在路上"), ("mem", "两条都要访存"), ("hold", "除法没算完，或存储器没应答"),
        ("fetch", "队列里的指令不够"), ("ctrl", "两条都可能改方向"), ("muldiv", "两条都要乘除"), ("alone", "必须单独走")]
CONFIGS = [("DUAL=0", "一次一条"), ("IQ_DEPTH=2", "取一对走一对"), ("", "双发射")]
# 编译器排指令：不写 -mtune 就是 rocket（GCC 源码 riscv.h 的 RISCV_TUNE_STRING_DEFAULT），单发射、按序；sifive-7-series 是双发射、按序
TUNES = [("-fno-schedule-insns -fno-schedule-insns2", "不排"), ("-mtune=rocket", "按单发射排"), ("-mtune=sifive-7-series", "按双发射排")]
LIMITS = [  # 名字, model.py 的开关
    ("一次一条", "--issue 1"), ("双发射，和 RTL 一样", ""), ("三发射", "--issue 3 --fetch 4 --queue 8"), ("四发射", "--issue 4 --fetch 4 --queue 8"),
    ("双发射，分支全猜对", "--perfect"), ("双发射，取指永远够", "--perfect --endless"), ("双发射，两个访存口", "--memports 2"),
    ("双发射，存数的数据可以晚给", "--storedata"), ("双发射，能用同周期前一条的结果", "--cascade"), ("双发射，取数和 ALU 一样快", "--fastload"),
    ("双发射，上面的全部去掉", "--perfect --endless --memports 2 --storedata --cascade --fastload"),
    ("四发射，上面的全部去掉", "--issue 4 --perfect --endless --memports 2 --storedata --cascade --fastload"), ("只受数据相关约束", "--limit")]
LATENCY = [0, 5, 10, 20, 40, 80]
ALIGN = "-falign-functions=8"
LOCK, BUILD = threading.Lock(), threading.Lock()


def digest(*parts) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.read_bytes() if isinstance(p, Path) else str(p).encode())
    return h.hexdigest()[:20]


RTL = sorted([*HERE.glob("*.sv"), *(HERE / "tb").glob("*"), *(ROOT / "cpu/common").glob("*.sv"), HERE / "Makefile"])


class Store:
    def __init__(self, fresh: bool):
        self.path = HERE / "build/measure.json"
        self.path.parent.mkdir(exist_ok=True)
        self.d = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() and not fresh else {}

    def get(self, key: str, make):
        if key not in self.d:
            res = make()
            with LOCK:
                self.d[key] = res
                self.path.write_text(json.dumps(self.d), encoding="utf-8")
        return self.d[key]


def sh(cmd: list[str], cwd: Path) -> str:
    p = subprocess.run(cmd, cwd=cwd, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        sys.exit(f"{' '.join(cmd)[:200]}\n{p.stdout[-1500:]}")
    return p.stdout


# ───────────────────────── 程序 ─────────────────────────
def cross(tool: str) -> str:
    """RISC-V 工具链里的一个程序"""
    return (riscv_prefix() or sys.exit("没有找到 RISC-V 编译器；运行 python3 tools/setup.py --riscv 安装")) + tool


def elf(name: str, flags: str = ALIGN, nops: int = 0) -> Path:
    """按 flags 编译 cpu/bench 里的一个程序，写进自己的 build/elf/。nops：在启动代码后面垫几条，让后面的代码整个挪动。
    源文件、选项都没有变就不重新编译。"""
    sys.path.insert(0, str(BENCH))
    import build as bench
    tag = "_".join(flags.replace("-", " ").replace("=", " ").split()) or "plain"
    out = HERE / "build/elf" / (tag + (f"_nop{nops}" if nops else "")) / f"{name}.elf"
    sources, own, _ = bench.PROGRAMS[name]
    gcc = [cross("gcc"), f"-march={bench.march('rv32im')}", *bench.COMMON]
    steps, objs = [], []
    # R（retain）不能少：没有人引用这一段，链接器的 --gc-sections 会把它整个扔掉，等于没有垫
    pad, filler = out.with_name("pad.S"), '        .section .text.init, "axR"\n' + "        nop\n" * nops
    for src in ["runtime/crt0.S", *([str(pad)] if nops else []), "runtime/rt.c", *sources]:
        obj = out.with_name(f"{name}-{Path(src).stem}.o")
        steps.append([*gcc, *flags.split(), *(["-std=gnu17"] if src.startswith("runtime/") else ['-DCOMPILER_FLAGS="-O2"', *own]), "-c", src, "-o", str(obj)])
        objs.append(str(obj))
    steps.append([*gcc, *bench.LINK, *objs, "-o", str(out), "-lc", "-lgcc"])
    key = digest(steps, filler if nops else "", *sorted((BENCH / "runtime").glob("*")), *(BENCH / s for s in sources), *sorted((BENCH / sources[0]).parent.glob("**/*.h")))
    stamp = out.with_suffix(".stamp")
    with BUILD:
        if not (out.exists() and stamp.exists() and stamp.read_text() == key):
            out.parent.mkdir(parents=True, exist_ok=True)
            pad.write_text(filler)
            for cmd in steps:
                sh(cmd, BENCH)
            stamp.write_text(key)
    return out


def address(path: Path, symbol: str = "main") -> int:
    text = sh([cross("nm"), str(path)], HERE)
    return int(next(t.split()[0] for t in text.split("\n") if t.split()[-1:] == [symbol]), 16)


def loops(flags: str) -> list[str]:
    """prog/poly.c 编译以后，循环体里的几行汇编。"""
    text = sh([cross("gcc"), "-O2", *flags.split(), "-march=rv32im", "-mabi=ilp32", "-S", "prog/poly.c", "-o", "-"], HERE)
    body = re.search(r"^(\.L\d+):\n((?:\t.*\n)*?\tb\w+\t[^\n]*\1\n)", text, re.M)
    return [" ".join(x.split()).replace(",", ", ") for x in body.group(2).strip().split("\n")]


# ───────────────────────── RTL ─────────────────────────
def simulator(params: str) -> str:
    with BUILD:
        return sh(["make", "-s", "sim-path", "MAP=platform", *params.split()], HERE).strip().split("\n")[-1]


def rtl(st: Store, params: str, path: Path, plus: str = "") -> dict:
    """跑一遍：逐条和模拟器核对，返回 --json 的那一行。"""
    def go():
        out = sh([simulator(params), "--json", *plus.split(), str(path)], HERE)
        return json.loads(next(t for t in out.split("\n") if t.startswith("{")))
    return st.get("rtl " + digest(params, plus, path, *RTL), go)


def modelled(st: Store, flags: str, path: Path, traces: dict) -> dict:
    def go():
        if path not in traces:
            traces[path] = model.read_trace(str(path))
        r = model.measure(traces[path], model.options(flags.split()))
        return {k: r[k] for k in ("insns", "cycles")}
    return st.get("model " + digest(flags, path, HERE / "model.py"), go)


def grid(rows: list[list[str]]) -> None:
    def wide(s: str) -> int:
        return sum(2 if ord(ch) > 0x2e80 else 1 for ch in s)
    w = [max(wide(r[k]) for r in rows) for k in range(len(rows[0]))]
    for r in rows:
        print("  ".join(r[k] + " " * (w[k] - wide(r[k])) if k == 0 else " " * (w[k] - wide(r[k])) + r[k] for k in range(len(r))).rstrip())


def ipc(r: dict) -> float:
    return r["insns"] / r["cycles"]


# ───────────────────────── 五张表 ─────────────────────────
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["ipc", "why", "limit", "shift", "tune", "memwall", "asm"])
    ap.add_argument("--names", default="")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args()
    st = Store(a.fresh)
    names = a.names.split(",") if a.names else NAMES
    pool = ThreadPoolExecutor(a.jobs)
    data: dict = {"names": names}

    if a.what == "ipc":
        jobs = [(p, n) for p, _ in CONFIGS for n in names]
        got = dict(zip(jobs, pool.map(lambda j: rtl(st, j[0], elf(j[1])), jobs)))
        data |= {"configs": [c[1] for c in CONFIGS], "rows": {n: [{"insns": got[p, n]["insns"], "cycles": got[p, n]["cycles"]} for p, _ in CONFIGS] for n in names}}
        if not a.json:
            grid([["程序", "指令"] + [f"{zh}：周期" if k == 0 else zh for k, (_, zh) in enumerate(CONFIGS)] + ["IPC"] + ["IPC"] * (len(CONFIGS) - 1) + ["速度之比"]]
                 + [[n, f"{r[0]['insns']:,}"] + [f"{x['cycles']:,}" for x in r] + [f"{ipc(x):.2f}" for x in r] + [f"{r[0]['cycles'] / r[-1]['cycles']:.2f} 倍"] for n, r in data["rows"].items()])
    elif a.what == "why":
        got = dict(zip(names, pool.map(lambda n: rtl(st, "", elf(n)), names)))
        data |= {"whys": WHYS, "rows": {n: {"slots": 2 * r["counted"], "ok": r["ok"], "squashed": r["squashed"], "branches": r["branches"], "wrong": r["wrong"], **{k: r[k] for k, _ in WHYS}} for n, r in got.items()}}
        if not a.json:
            used = [(k, zh) for k, zh in WHYS if any(r[k] for r in got.values())]
            grid([["程序", "装了指令"] + [k for k, _ in used]] + [[n, f"{50 * r['ok'] / r['counted']:.1f} %"] + [f"{50 * r[k] / r['counted']:.1f}" for k, _ in used] for n, r in got.items()])
            print("各列是空着的槽占全部槽的百分比：" + "；".join(f"{k} {zh}" for k, zh in used))
    elif a.what == "limit":
        traces: dict = {}
        rows = {n: [modelled(st, f, elf(n), traces) for _, f in LIMITS] for n in names}
        data |= {"limits": [z for z, _ in LIMITS], "rows": rows}
        if not a.json:
            grid([["IPC"] + names] + [[zh] + [f"{ipc(rows[n][k]):.2f}" for n in names] for k, (zh, _) in enumerate(LIMITS)])
    elif a.what == "shift":
        for n in names:                                  # 真的挪动了吗？没有挪动，下面的差全是 0，看上去却像一个结论
            if (moved := address(elf(n, "", 1)) - address(elf(n, ""))) != 4:
                sys.exit(f"{n}：main 应当挪动 4 个字节，实际挪动了 {moved} 个")
        jobs = [(p, k, n) for p in ("DUAL=0", "") for k in (0, 1) for n in names]
        got = dict(zip(jobs, pool.map(lambda j: rtl(st, j[0], elf(j[2], "", j[1])), jobs)))
        data |= {"rows": {n: {c: [got[p, k, n]["cycles"] for k in (0, 1)] for c, p in (("single", "DUAL=0"), ("dual", ""))} for n in names}}
        if not a.json:
            grid([["周期数", "一次一条", "挪 4 个字节", "差", "双发射", "挪 4 个字节", "差"]]
                 + [[n] + [x for c in ("single", "dual") for x in (f"{r[c][0]:,}", f"{r[c][1]:,}", f"{100 * (r[c][1] / r[c][0] - 1):+.1f} %")] for n, r in data["rows"].items()])
    elif a.what == "asm":
        data = {"tunes": [z for _, z in TUNES[1:]], "loops": [loops(f) for f, _ in TUNES[1:]]}
        if not a.json:
            for (f, z), code in zip(TUNES[1:], data["loops"]):
                print(f"{z}（{f}）\n        " + "\n        ".join(code))
    elif a.what == "tune":
        jobs = [(f, n) for f, _ in TUNES for n in names]
        elfs = dict(zip(jobs, pool.map(lambda j: elf(j[1], f"{ALIGN} {j[0]}"), jobs)))
        both = [(p, *j) for p in ("DUAL=0", "") for j in jobs]
        got = dict(zip(both, pool.map(lambda j: rtl(st, j[0], elfs[j[1], j[2]]), both)))
        data |= {"tunes": [z for _, z in TUNES], "rows": {n: {k: [{x: got[p, f, n][x] for x in ("insns", "cycles", "late", "wrong")} for f, _ in TUNES] for k, p in (("single", "DUAL=0"), ("dual", ""))} for n in names}}
        if not a.json:
            grid([["程序"] + [f"{core}：{z}" for core in ("一次一条", "双发射") for _, z in TUNES]]
                 + [[n] + [f"{x['cycles']:,}" for k in ("single", "dual") for x in r[k]] for n, r in data["rows"].items()])
    else:
        jobs = [(p, t, n) for n in names for p in ("DUAL=0", "") for t in LATENCY]
        got = dict(zip(jobs, pool.map(lambda j: rtl(st, j[0], elf(j[2]), f"+miss={j[1]}" if j[1] else ""), jobs)))
        data |= {"latency": LATENCY, "rows": {n: {k: [got[p, t, n]["cycles"] for t in LATENCY] for k, p in (("single", "DUAL=0"), ("dual", ""))} for n in names}}
        if not a.json:
            grid([["速度之比"] + [("一直命中" if t == 0 else f"miss 等 {t}") for t in LATENCY]]
                 + [[n] + [f"{s / d:.2f}" for s, d in zip(r["single"], r["dual"])] for n, r in data["rows"].items()])
    if a.json:
        print(json.dumps(data, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
