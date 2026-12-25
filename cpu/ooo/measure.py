#!/usr/bin/env python3
"""书里几张表的数据，全部来自真实的运行（make race、make window、make latency、make why、make recover、make perf 调用）。
C 程序和双发射那一章用的是同一批 ELF 文件（cpu/dual/measure.py 编译），双发射的周期数也是现跑的。

用法：python3 -B measure.py 名字 [--json] [--fresh] [--jobs 2]
  race      十个 C 程序：双发射和乱序各要多少个周期
  latency   三个小循环，存储器越来越慢：能重叠的 miss 和不能重叠的 miss
  window    ROB 从 4 项到 64 项
  why       每次没有用上的派遣机会是因为什么
  recover   猜错的分支从算出来到提交，等了几个周期（用时空图的记录数）
  misses    会 miss 的那几个程序：窗口加大，再把乘除的 station 加大，各快多少
  perf      一批程序的周期数和 perf.json 里记的比，变慢了就报错；--save 重新记一份
结果记在 build/measure.json，源文件没有变就直接用上次的。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DUAL = ROOT / "cpu/dual"
sys.path[:0] = [str(HERE), str(DUAL), str(ROOT / "tools")]
import measure as dual  # noqa: E402  （cpu/dual/measure.py：编译 C 程序，缓存）
import view  # noqa: E402
from env import tool_env  # noqa: E402

if Path(dual.__file__).parent == HERE:                   # 两个目录里都有 measure.py：要的是双发射的那一个
    import importlib.util
    spec = importlib.util.spec_from_file_location("dual_measure", DUAL / "measure.py")
    dual = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dual)

NAMES = dual.NAMES
LATENCY = [0, 10, 20, 30, 40]
WINDOWS = [(4, 2, 2), (8, 4, 4), (16, 8, 8), (32, 16, 16), (64, 32, 16)]             # ROB、整数 station、访存队列一起变
LOOPS = {"gather": 48, "chase": 48, "copy4": 32}         # 小循环 → 转几圈
RTL = sorted([*HERE.glob("*.sv"), *(p for p in (HERE / "tb").glob("*") if not p.name.startswith("fv")), *DUAL.glob("*.sv"), DUAL / "tb/sim_main.cpp", *(ROOT / "cpu/common").glob("*.sv"), HERE / "Makefile"])
RTL_DUAL = sorted([*DUAL.glob("*.sv"), *(p for p in (DUAL / "tb").glob("*") if p.suffix in (".sv", ".cpp")), *(ROOT / "cpu/common").glob("*.sv")])
LOCK = threading.Lock()


class Store(dual.Store):
    def __init__(self, fresh: bool):
        super().__init__(fresh)
        self.path = HERE / "build/measure.json"
        self.path.parent.mkdir(exist_ok=True)
        self.d = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() and not fresh else {}


def sh(cmd: list[str], cwd: Path = HERE) -> str:
    return dual.sh(cmd, cwd)


def size(rob: int, rs: int, lsq: int) -> str:
    return "" if (rob, rs, lsq) == (16, 8, 8) else f"ROB={rob} RS={rs} LSQ={lsq}"


def simulator(core: str, params: str, platform: bool) -> Path:
    folder = DUAL if core == "dual" else HERE
    with LOCK:
        return folder / sh(["make", "-s", "sim-path", *(["MAP=platform"] if platform else []), *params.split()], folder).strip().split("\n")[-1]


def run(st: Store, core: str, params: str, prog: Path, plus: str = "") -> dict:
    """跑一遍：逐条和模拟器核对，返回 --json 的那一行。"""
    def go():
        exe = simulator(core, params, prog.suffix == ".elf")
        out = sh([str(exe), "--json", *plus.split(), str(prog)], exe.parents[2])
        return json.loads(next(t for t in out.split("\n") if t.startswith("{")))
    return st.get("run " + dual.digest(core, params, plus, prog, *(RTL_DUAL if core == "dual" else RTL)), go)


def small(name: str) -> Path:
    with LOCK:
        sh(["make", "-s", "B=build", f"build/{name}.hex"])      # 外层 make 换过 B 的时候，这里仍然要 build/
    return HERE / f"build/{name}.hex"


def recover(st: Store, name: str) -> list[int]:
    """每条猜错的分支：算出方向的那个周期到提交的那个周期，隔了几个周期。"""
    def go():
        exe = f"build/{name}.recover"
        with LOCK:
            bench = sh(["make", "-s", "tb-path", "MAP=platform"]).strip().split("\n")[-1]
        sim = simulator("ooo", "", True)                 # 它能把 ELF 变成 machine.sv 会读的十六进制文件
        sh([str(sim), "--quiet", "--hex", f"{exe}.hex", str(dual.elf(name))])
        subprocess.run(["vvp", "-n", bench, f"+hex={exe}.hex", f"+pipe={exe}.pipe", "+max=40000"], cwd=HERE, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, check=False)          # 四万个周期，够数了
        rows = view.read_pipe(str(HERE / f"{exe}.pipe"))["rows"]
        dead = {r["dead"] for r in rows if r["dead"]}
        return [r["r"] - r["x"] for r in rows if r["r"] in dead and r["insn"] & 0x7F in (0x63, 0x67, 0x6F) and not r["trap"]]
    return st.get("recover " + dual.digest(name, dual.elf(name), HERE / "view.py", *RTL), go)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["race", "latency", "window", "why", "recover", "misses", "perf"])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--jobs", type=int, default=2)
    a, _ = ap.parse_known_args()
    st, pool = Store(a.fresh), ThreadPoolExecutor(a.jobs)
    data: dict = {"names": NAMES}

    if a.what == "race":
        jobs = [(c, n, p) for p in ("", "+miss=20") for c in ("dual", "ooo") for n in NAMES]
        got = dict(zip(jobs, pool.map(lambda j: run(st, j[0], "", dual.elf(j[1]), j[2]), jobs)))
        data["rows"] = {n: {k: {x: got[c, n, p][x] for x in ("insns", "cycles", "branches", "wrong", "squashed")} for k, c, p in (("dual", "dual", ""), ("ooo", "ooo", ""), ("dual_miss", "dual", "+miss=20"), ("ooo_miss", "ooo", "+miss=20"))} for n in NAMES}
        table = [["程序", "双发射", "乱序", "IPC", "IPC", "乱序是双发射的"]] + [[n, f"{r['dual']['cycles']:,}", f"{r['ooo']['cycles']:,}", f"{r['dual']['insns'] / r['dual']['cycles']:.2f}", f"{r['ooo']['insns'] / r['ooo']['cycles']:.2f}", f"{r['dual']['cycles'] / r['ooo']['cycles']:.2f} 倍"] for n, r in data["rows"].items()]
    elif a.what == "latency":
        cores = [("dual", "", "双发射"), ("ooo", "", "乱序，ROB 16 项"), ("ooo", size(*WINDOWS[4]), "乱序，ROB 64 项")]
        jobs = [(c, p, n, t) for n in LOOPS for c, p, _ in cores for t in LATENCY]
        got = dict(zip(jobs, pool.map(lambda j: run(st, j[0], j[1], small(j[2]), f"+lat={j[3]}" if j[3] else "")["cycles"], jobs)))
        data = {"latency": LATENCY, "cores": [z for _, _, z in cores], "rows": {n: [[got[c, p, n, t] / LOOPS[n] for t in LATENCY] for c, p, _ in cores] for n in LOOPS}}
        table = [["每圈几个周期"] + [f"多等 {t}" for t in LATENCY]] + [[f"{n}：{z}"] + [f"{x:.1f}" for x in xs] for n, rows in data["rows"].items() for z, xs in zip(data["cores"], rows)]
    elif a.what == "window":
        progs = [("gather", small("gather"), "+lat=20"), ("chase", small("chase"), "+lat=20"), ("copy4", small("copy4"), "+lat=20")] + [(n, dual.elf(n), "") for n in ("coremark", "matmul", "sort")]
        jobs = [("ooo", size(*w), k) for k in range(len(progs)) for w in WINDOWS] + [(c, p, k) for k in range(len(progs)) for c, p in (("ooo", "WIDTH=1"), ("dual", "DUAL=0"))]
        got = dict(zip(jobs, pool.map(lambda j: run(st, j[0], j[1], progs[j[2]][1], progs[j[2]][2]), jobs)))

        def ipc(*j) -> float:
            return got[j]["insns"] / got[j]["cycles"]
        data = {"rob": [w[0] for w in WINDOWS], "rows": {p[0]: [ipc("ooo", size(*w), k) for w in WINDOWS] for k, p in enumerate(progs)},
                "one": {p[0]: [ipc("dual", "DUAL=0", k), ipc("ooo", "WIDTH=1", k)] for k, p in enumerate(progs)}}        # 一次一条：按序，乱序（ROB 16 项）
        data["queue"] = [run(st, "ooo", p, small("copy4"), "+lat=20")["cycles"] / LOOPS["copy4"] for p in ("", "LSQ=16")]      # 只加大访存队列，copy4 一圈几个周期
        table = [["IPC"] + [f"ROB {w[0]}" for w in WINDOWS] + ["按序，一次一条", "乱序，一次一条"]] + [[n] + [f"{x:.2f}" for x in xs + data["one"][n]] for n, xs in data["rows"].items()]
    elif a.what == "why":
        got = dict(zip(NAMES, pool.map(lambda n: run(st, "ooo", "", dual.elf(n)), NAMES)))
        whys = [("late", "等操作数"), ("refill", "改了方向，新指令还在路上"), ("fetch", "队列里的指令不够"), ("rob", "ROB 满了"), ("rs", "reservation station 满了"), ("lsq", "访存队列满了"), ("drain", "等前面的全部提交"), ("alone", "CSR 一类，必须单独走")]
        whys = [w for w in whys if any(r[w[0]] for r in got.values())]
        data |= {"whys": whys, "rows": {n: {"slots": 2 * r["counted"], "ok": r["ok"] - r["squashed"], "squashed": r["squashed"], **{k: r[k] for k, _ in whys}} for n, r in got.items()}}
        table = [["程序", "提交了", "后来作废"] + [k for k, _ in whys]] + [[n] + [f"{100 * r[k] / r['slots']:.1f}" for k in ["ok", "squashed"] + [w for w, _ in whys]] for n, r in data["rows"].items()]
    elif a.what == "recover":
        names = ["sort", "fib", "interp", "coremark"]
        data = {"names": names, "rows": {n: recover(st, n) for n in names}}
        table = [["程序", "看了几条猜错的分支", "平均等几个周期", "一个周期就提交的"]] + [[n, str(len(x)), f"{sum(x) / len(x):.2f}", f"{100 * sum(v == 1 for v in x) / len(x):.0f} %"] for n, x in data["rows"].items()]
    elif a.what == "misses":
        big = size(*WINDOWS[4])
        cores = [("dual", "", "双发射"), ("ooo", "", "乱序，ROB 16 项"), ("ooo", big, "ROB 64 项"), ("ooo", big + " MDRS=8", "再把乘除 station 加到 8 格")]
        base0 = dict(zip(NAMES, pool.map(lambda n: run(st, "dual", "", dual.elf(n))["cycles"], NAMES)))
        jobs = [(c, p, n) for n in NAMES for c, p, _ in cores]
        got = dict(zip(jobs, pool.map(lambda j: run(st, j[0], j[1], dual.elf(j[2]), "+miss=20"), jobs)))
        data |= {"cores": [z for _, _, z in cores], "extra": {n: got["dual", "", n]["cycles"] / base0[n] - 1 for n in NAMES},
                 "rows": {n: [got[c, p, n]["cycles"] for c, p, _ in cores] for n in NAMES}, "rs": {n: [50 * got[c, p, n]["rs"] / got[c, p, n]["counted"] for c, p, _ in cores] for n in NAMES}}
        table = [["miss 等 20 个周期"] + data["cores"] + ["双发射比不 miss 时多"]] + [[n] + [f"{x:,}" for x in xs] + [f"{100 * data['extra'][n]:.1f} %"] for n, xs in data["rows"].items()]
    else:
        base = HERE / "perf.json"
        progs = [small(n) for n in ("sum", "fib", "hz_load", "hz_branch", "tomasulo", "gather", "chase", "copy4", "alias", "wrong")]
        dut = next((x for x in sys.argv if x.startswith("exe=")), "")
        exe = Path(dut[4:]) if dut else simulator("ooo", "", False)
        now = {}
        for plus in ("", "+lat=12"):
            for t in sh([str(exe), "--json", "--max", "20000", *([plus] if plus else []), *map(str, progs)]).split("\n"):
                if t.startswith("{"):
                    r = json.loads(t)
                    now[r["name"] + plus] = [r["insns"], r["cycles"]]
        if a.save:
            base.write_text(json.dumps(now, indent=0) + "\n", encoding="utf-8")
        want = json.loads(base.read_text(encoding="utf-8"))
        changed = [n for n in want if n in now and now[n][0] != want[n][0]]
        if changed:                                      # 程序换过了，旧的周期数就不能拿来比
            print(f"FAIL  {changed[0]} 的指令条数和 perf.json 里记的不一样：程序改过了，用 MEASUREFLAGS=--save 重新记一份")
            return 1
        want, now = {n: v[1] for n, v in want.items()}, {n: v[1] for n, v in now.items()}
        slow = {n: (want[n], now[n]) for n in want if now.get(n, 10**9) > want[n]}
        for n, (x, y) in list(slow.items())[:5]:
            print(f"FAIL  {n}：原来 {x} 个周期，现在 {y} 个")
        total, new = sum(want.values()), sum(now.values())
        print(f"FAIL  {len(want)} 个程序里有 {len(slow)} 个变慢了" if slow else f"PASS  {len(want)} 个程序没有一个变慢：一共 {new} 个周期，记录是 {total} 个")
        return 1 if slow else 0
    if a.json:
        print(json.dumps(data, ensure_ascii=False))
    else:
        dual.grid(table)
    return 0


if __name__ == "__main__":
    sys.exit(main())
