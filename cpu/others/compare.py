#!/usr/bin/env python3
"""把几颗处理器放在一起量。每个数字都来自真实的运行，算过的记在 build/compare.json，源文件没有变就不再算。

    python3 compare.py cycles              同样的 C 程序各要多少个周期（RV32I）；--isa rv32im 换成带乘除法的几颗
    python3 compare.py cost                每一种指令各要几个周期
    python3 compare.py latency             存储器越来越慢时，CPI 怎么变
    python3 compare.py size                综合到 ECP5 FPGA：要多少资源
    python3 compare.py mhz                 再布局布线：最高多少 MHz（每颗跑三个种子，慢）
    python3 compare.py gates               换成 sky130 标准单元：逻辑相当于多少个与非门，寄存器堆另算

选项：--cores a,b 只要这几颗；--json 输出给画图脚本；--fresh 重新算；--jobs N 同时跑几个
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import math
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import flow  # noqa: E402
from cores import CORES, SYNTH_PATCH  # noqa: E402
from flow import BUILD, ROOT, run  # noqa: E402

MAIN = ["single", "pipe", "multi", "serv", "serv4", "pico", "vex", "sys", "sys_c", "hazard3", "ibex"]
WITH_M = ["pico_m", "sys_m", "hazard3_m", "ibex_m"]
PROGRAMS = ["coremark", "dhrystone", "sort", "crc", "list", "interp", "fib", "copy"]
LATENCY = [1, 2, 4, 8]
LOCK = threading.Lock()


def digest(*parts) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.read_bytes() if isinstance(p, Path) else str(p).encode())
    return h.hexdigest()[:24]


class Store:
    """算过的结果。键里有全部输入的校验和，所以改了任何一个源文件，旧的结果自动作废。"""

    def __init__(self, fresh: bool):
        self.path = BUILD / "compare.json"
        self.path.parent.mkdir(exist_ok=True)
        self.d = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() and not fresh else {}

    def get(self, key: str, make):
        if key not in self.d:
            res = make()
            with LOCK, open(self.path.with_suffix(".lock"), "w") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)                  # 同时开着两份也不会互相覆盖
                if self.path.exists():
                    self.d = {**json.loads(self.path.read_text(encoding="utf-8")), **self.d}
                self.d[key] = res
                self.path.write_text(json.dumps(self.d), encoding="utf-8")
        return self.d[key]


# ───────────────────────── 周期 ─────────────────────────
def measure(st: Store, name: str, files: list[Path], lat: int) -> dict:
    """在一颗核上跑一个程序，逐条和模拟器核对；返回 sim 的那行 JSON"""
    sim = flow.build(name)

    def go():
        p = run([sim, "--json", "--lat", str(lat), *files])
        rows = [json.loads(t) for t in p.stdout.splitlines() if t.startswith("{")]
        if p.returncode or len(rows) != len(files):
            sys.exit(f"FAIL  {name}：{p.stdout[-2000:]}")
        return rows
    return st.get("run " + digest(sim.parent / "stamp", lat, *files), go)


def lat_for(name: str, lat: int) -> int:
    return 0 if CORES[name].ideal else lat


def cycles(st: Store, names: list[str], isa: str, pool) -> dict:
    elfs = {(p, base): flow.program(p, isa, base) for p in PROGRAMS for base in {CORES[n].base for n in names}}
    for n in names:
        flow.build(n)                            # 先编译好，免得几个线程同时编译同一颗
    jobs = [(n, p) for n in names for p in PROGRAMS]
    got = dict(zip(jobs, pool.map(lambda j: measure(st, j[0], [elfs[j[1], CORES[j[0]].base]], lat_for(j[0], 1))[0], jobs)))
    rows = {}
    for n in names:
        cpi = {p: got[n, p]["region_cycles"] / got[n, p]["region_insns"] for p in PROGRAMS}
        cm = got[n, "coremark"]
        rows[n] = {"cpi": cpi, "mean": math.exp(sum(math.log(v) for v in cpi.values()) / len(cpi)), "coremark_cycles": cm["region_cycles"],
                   "coremark_per_mhz": 2e6 / cm["region_cycles"], "fetches": cm["region_fetches"] / cm["region_insns"]}
    return {"isa": isa, "programs": PROGRAMS, "insns": {p: got[names[0], p]["region_insns"] for p in PROGRAMS}, "rows": rows}


# ───────────────────────── 每种指令要几个周期 ─────────────────────────
N = 64
# 名字: (说明, 一份的写法, 一份里除了它自己还有哪些别的指令)
COSTS: dict[str, tuple[str, str, list[str]]] = {
    "add": ("加法，互不相关", "addi x5, x6, 1", []),
    "dep": ("加法，用前一条的结果", "addi x5, x5, 1", []),
    "sll1": ("移 1 位", "slli x5, x6, 1", []),
    "sll31": ("移 31 位", "slli x5, x6, 31", []),
    "lw": ("取数", "lw x5, 0(x10)", []),
    "use": ("取数，下一条马上用", "lw x5, 0(x10)\n add x8, x5, x6", ["add"]),
    "sw": ("存数", "sw x6, 0(x10)", []),
    "bnt": ("分支，不跳", "bne x0, x0, L{i}\nL{i}:", []),
    "bt": ("分支，跳", "beq x0, x0, L{i}\n addi x7, x7, 1\nL{i}:", []),
    "jal": ("jal", "jal x0, L{i}\n addi x7, x7, 1\nL{i}:", []),
    "jalr": ("jalr", "auipc x9, 0\n jalr x0, 12(x9)\n addi x7, x7, 1", ["add"]),
}


def cost_program(kind: str, n: int, base: int = 0) -> Path:
    out = BUILD / "cost" / f"{kind}_{n}{'_high' if base else ''}.s"
    out.parent.mkdir(parents=True, exist_ok=True)
    body = "\n".join(" " + COSTS[kind][1].format(i=i) for i in range(n))
    text = f" li gp, 1\n li x6, 0x155\n li x10, {base + 0x800:#x}\n li x5, 0\n li x8, 0\n nop\n nop\n nop\n slti x0, x0, 1\n{body}\n slti x0, x0, 2\n nop\n nop\n ebreak\n"
    if not out.exists() or out.read_text() != text:
        out.write_text(text)
    return flow.assemble(out, base)


def cost(st: Store, names: list[str], pool) -> dict:
    kinds = list(COSTS)
    files = {c: [cost_program(k, n, CORES[c].base) for k in kinds for n in (N, 0)] for c in names}
    for n in names:
        flow.build(n)
    got = dict(zip(names, pool.map(lambda c: measure(st, c, files[c], lat_for(c, 1)), names)))
    rows = {}
    for n in names:
        raw = {k: (got[n][2 * i]["region_cycles"] - got[n][2 * i + 1]["region_cycles"]) / N for i, k in enumerate(kinds)}
        rows[n] = {k: raw[k] - sum(raw[o] for o in COSTS[k][2]) for k in kinds}
    return {"kinds": {k: COSTS[k][0] for k in kinds}, "rows": rows}


def latency(st: Store, names: list[str], prog: str, pool) -> dict:
    names = [n for n in names if not CORES[n].ideal]
    for n in names:
        flow.build(n)
    elfs = {n: flow.program(prog, CORES[n].isa, CORES[n].base) for n in names}
    jobs = [(n, lat) for n in names for lat in LATENCY]
    got = dict(zip(jobs, pool.map(lambda j: measure(st, j[0], [elfs[j[0]]], j[1])[0], jobs)))
    return {"program": prog, "latency": LATENCY, "rows": {n: [got[n, x]["region_cycles"] / got[n, x]["region_insns"] for x in LATENCY] for n in names}}


# ───────────────────────── 面积和频率 ─────────────────────────
PNR = ["nextpnr-ecp5", "--25k", "--package", "CABGA256", "--speed", "6", "--lpf-allow-unconstrained", "--freq", "50", "--timing-allow-fail"]


def yosys(log: Path | None, script: str):
    """在课程的根目录里运行，文件名都写相对路径：根目录的路径里就算有空格也不要紧"""
    return run(["yosys", "-q", *(["-l", log] if log else []), "-p", script], ROOT)


def short(p: Path) -> str:
    return str(p.relative_to(ROOT))


def reader(name: str, hierarchy: bool = False, top: str = "shell") -> str:
    """Yosys 读入这颗核的命令。hierarchy：slang 前端默认把所有的层次拍平，读代码时要留着。top：外壳，或者转接头自己"""
    c = flow.core(name)
    files = " ".join(map(short, flow.sources(c, patch=SYNTH_PATCH.get(c.src), into=BUILD / f"patched_{c.src}")))
    shell = f"read_verilog -sv {short(HERE / 'tb/shell.sv')}"
    incs = " ".join(f"-I{short(d)}" for d in flow.includes(c))
    defs = " ".join(f"-D{d}" for d in c.defs)
    if c.slang:
        params = " ".join(f"-G {k}={v}" for k, v in c.params.items())
        more = "--ignore-assertions" + (" --keep-hierarchy" if hierarchy else "")
        return f"read_slang --top dut {params} {defs} {incs} {more} {files}; {shell}"
    if c.params and top == "shell":
        shell = shell.replace("-sv", "-sv -DDUT_PARAMS=" + ",".join(f".{k}({v})" for k, v in c.params.items()))
    sets = " ".join(f"-set {k} {v}" for k, v in c.params.items()) if top == "dut" else ""
    return f"read_verilog -sv {defs} {incs} {files}" + (f"; chparam {sets} dut" if sets else "") + f"; {shell}"


def netlist(st: Store, name: str) -> dict:
    """综合到 ECP5，数各种单元；网表留在 build/size/，算频率时接着用"""
    empty = name.startswith("empty")
    one_port = " -DONE_PORT" if name == "empty1" else ""
    shell = HERE / "tb/shell.sv"
    read = f"read_verilog -sv -DEMPTY{one_port} {short(shell)}" if empty else reader(name)
    inputs = [shell] + ([] if empty else [*flow.sources(flow.core(name)), HERE / "adapters/ports.svh"])
    base = BUILD / "size" / name
    base.parent.mkdir(parents=True, exist_ok=True)

    def go():
        p = yosys(None, f"{read}; synth_ecp5 -top shell -json {short(base)}.json; tee -q -o {short(base)}.stat stat -json")
        if p.returncode:
            sys.exit(f"FAIL  {name}：综合没有成功\n{p.stdout[-2500:]}")
        n = json.loads(base.with_suffix(".stat").read_text())["design"]["num_cells_by_type"]
        # 进位单元 CCU2C 占两个查找表的位置，16×4 的 LUT RAM 占四个：和 nextpnr 数 TRELLIS_COMB 的办法一样
        return {"lut": n.get("LUT4", 0) + 2 * n.get("CCU2C", 0) + 4 * n.get("TRELLIS_DPR16X4", 0), "ff": n.get("TRELLIS_FF", 0),
                "lutram": n.get("TRELLIS_DPR16X4", 0), "bram": n.get("DP16KD", 0), "dsp": n.get("MULT18X18D", 0)}
    key = "net " + digest(read, "v2", *inputs)
    if key in st.d and not base.with_suffix(".json").exists():
        del st.d[key]
    return st.get(key, go)


def size(st: Store, names: list[str], pool) -> dict:
    """外壳自己占的已经减掉"""
    base = {False: netlist(st, "empty"), True: netlist(st, "empty1")}
    got = dict(zip(names, pool.map(lambda n: netlist(st, n), names)))
    return {"rows": {n: {k: g[k] - base[CORES[n].one_port][k] for k in g} for n, g in got.items()}}


def mhz(st: Store, names: list[str], pool, seeds: int = 3) -> dict:
    """布局布线三次（种子不同，结果就不同），取中间的那个。只算触发器到触发器，不含存储器"""
    def one(name: str) -> dict:
        netlist(st, name)
        base = BUILD / "size" / name

        def go():
            got = []
            for seed in range(1, seeds + 1):
                q = run([*PNR, "--json", f"{base}.json", "--seed", str(seed)])
                if q.returncode:
                    sys.exit(f"FAIL  {name}：布局布线没有成功\n{q.stdout[-2000:]}")
                got.append(float(re.findall(r"Max frequency for clock.*?: ([\d.]+) MHz", q.stdout)[-1]))
            return sorted(got)
        all_ = st.get("mhz " + digest(base.with_suffix(".json"), seeds, PNR), go)
        return {"mhz": all_[len(all_) // 2], "all": all_}
    names = [n for n in names if not CORES[n].ideal]             # 理想存储器的几颗：存储器夹在路径中间，单独量没有意义
    return {"rows": dict(zip(names, pool.map(one, names)))}


def gates(st: Store, names: list[str], pool) -> dict:
    """逻辑部分用 sky130 的标准单元综合；写成数组的寄存器堆和 cache 不展开，只数它有多少位"""
    import pdks
    p = pdks.get("sky130")
    lib = pdks.corner_file(p, "tt")
    if not lib.exists():
        sys.exit(f"没有找到 {lib.name}；先运行 {p['setup']}")
    nand = float(re.search(r'cell\s*\(\s*"?sky130_fd_sc_hd__nand2_1"?\s*\).*?\n\s*area\s*:\s*([\d.]+)', lib.read_text(), re.S).group(1))
    out = BUILD / "gates"
    out.mkdir(parents=True, exist_ok=True)

    def one(name: str) -> dict:
        read = reader(name, top="dut")

        def go():
            stat, mem, cells = out / f"{name}.stat", out / f"{name}.mem", short(lib)
            avoid = " ".join(f"-dont_use {x}" for x in p["dont_use"])
            script = (f"{read}; hierarchy -top dut; proc; flatten; opt -full; wreduce; peepopt; opt_clean; alumacc; share; opt; memory -nomap; opt_clean; "
                      f"tee -q -o {short(mem)} stat -json; fsm; opt -fast -full; techmap; opt -fast; dfflegalize -cell $_DFF_P_ x -cell $_DFF_PN0_ x -cell $_DFF_PN1_ x; opt -fast; abc -g simple; opt -fast; "
                      f"dfflibmap -liberty {cells}; abc -liberty {cells} {avoid}; opt_clean; tee -q -o {short(stat)} stat -liberty {cells} -json")
            q = yosys(out / f"{name}.log", script)
            if q.returncode:
                sys.exit(f"FAIL  {name}：综合没有成功\n{q.stdout[-2500:]}")
            area = float(json.loads(stat.read_text())["design"]["area"])
            bits = int(json.loads(mem.read_text())["design"].get("num_memory_bits", 0))
            return {"ge": area / nand, "area": area, "bits": bits}
        c = flow.core(name)
        return st.get("gates " + digest(read, lib.name, "v2", *flow.sources(c), HERE / "adapters/ports.svh"), go)
    return {"nand": nand, "rows": dict(zip(names, pool.map(one, names)))}


# ───────────────────────── 打印 ─────────────────────────
def grid(rows: list[list[str]], left: int = 1) -> None:
    def wide(s: str) -> int:
        return sum(2 if ord(ch) > 0x2e80 else 1 for ch in s)
    w = [max(wide(r[k]) for r in rows) for k in range(len(rows[0]))]
    for r in rows:
        print("  ".join(r[k] + " " * (w[k] - wide(r[k])) if k < left else " " * (w[k] - wide(r[k])) + r[k] for k in range(len(r))).rstrip())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["cycles", "cost", "latency", "size", "mhz", "gates"])
    ap.add_argument("--cores", default="")
    ap.add_argument("--isa", default="rv32i")
    ap.add_argument("--program", default="coremark")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--jobs", type=int, default=flow.JOBS)
    a = ap.parse_args()
    names = a.cores.split(",") if a.cores else (WITH_M if a.isa == "rv32im" else MAIN)
    for n in names:
        flow.core(n)
    st, pool = Store(a.fresh), ThreadPoolExecutor(a.jobs)

    if a.what == "cycles":
        d = cycles(st, names, a.isa, pool)
        if not a.json:
            grid([["CPI", *PROGRAMS, "几何平均"]] + [[n, *[f"{r['cpi'][p]:.2f}" for p in PROGRAMS], f"{r['mean']:.2f}"] for n, r in d["rows"].items()])
            print("指令条数：" + "，".join(f"{p} {d['insns'][p]:,}" for p in PROGRAMS))
    elif a.what == "cost":
        d = cost(st, names, pool)
        if not a.json:
            grid([["周期", *names]] + [[zh, *[f"{d['rows'][n][k]:.1f}".replace(".0", "") for n in names]] for k, zh in d["kinds"].items()])
    elif a.what == "latency":
        d = latency(st, names, a.program, pool)
        if not a.json:
            grid([[f"{a.program} 的 CPI", *[f"latency {x}" for x in LATENCY]]] + [[n, *[f"{v:.2f}" for v in r]] for n, r in d["rows"].items()])
    elif a.what == "size":
        d = size(st, names, pool)
        if not a.json:
            grid([["ECP5", "查找表", "触发器", "其中 LUT RAM", "块 RAM", "乘法器"]]
                 + [[n, f"{r['lut']}", f"{r['ff']}", f"{r['lutram']}", f"{r['bram']}", f"{r['dsp']}"] for n, r in d["rows"].items()])
    elif a.what == "mhz":
        d = mhz(st, names, pool)
        if not a.json:
            grid([["ECP5-25", "MHz", "三个种子"]] + [[n, f"{r['mhz']:.0f}", "、".join(f"{x:.0f}" for x in r["all"])] for n, r in d["rows"].items()])
    elif a.what == "gates":
        d = gates(st, names, pool)
        if not a.json:
            grid([["sky130", "逻辑，GE", "数组，位"]] + [[n, f"{r['ge']:,.0f}", f"{r['bits']}"] for n, r in d["rows"].items()])
            print(f"GE：面积除以一个 nand2_1（{d['nand']:.3f} µm²）")
    if a.json:
        print(json.dumps(d, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
