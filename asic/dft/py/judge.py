"""几道练习的裁判（由 make ex-名字 调用）。

    python3 py/judge.py pick      ex/pick.txt        你挑的几组输入，能不能测出 maj3 的全部故障
    python3 py/judge.py testpoint ex/testpoint.sv    加了观测点的比较器：功能没变，随机输入测得动
    python3 py/judge.py slowwdt   ex/slowwdt.sv      每个触发器都能放进 scan chain
    python3 py/judge.py myfsim    ex/myfsim.py       你写的故障仿真，和裁判算的一样
    python3 py/judge.py regs31    ex/regs31.sv       寄存器堆里没有多余的东西：每个故障都测得出来
"""
from __future__ import annotations

import importlib.util
import os
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from atpg import DEAD, GAVE_UP, Question, solve
from fsim import all_faults, collapse, fault_name, first_hits, random_vectors
from netlist import LIB, ROOT, Netlist

HERE = Path(__file__).resolve().parents[1]
DONT = "-dont_use sky130_fd_sc_hd__lpflow* -dont_use sky130_fd_sc_hd__clk*"


def yosys(script: str) -> subprocess.CompletedProcess:
    return subprocess.run(["yosys", "-q", "-p", script], capture_output=True, text=True, check=False)


def to_cells(src: Path, top: str, out: Path) -> Netlist:
    r = yosys(f"read_verilog -sv {src}; synth -top {top} -flatten; dfflibmap -liberty {LIB} {DONT}; abc -liberty {LIB} {DONT}; opt_clean -purge; setundef -zero; "
              f"hilomap -hicell sky130_fd_sc_hd__conb_1 HI -locell sky130_fd_sc_hd__conb_1 LO; rename -enumerate -pattern n% w:*; rename -enumerate -pattern g% c:*; write_json {out}")
    if r.returncode:
        raise SystemExit(f"FAIL  综合没有通过：\n{(r.stdout + r.stderr)[-800:]}")
    return Netlist(out)


def pick(path: Path) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "maj3.json"
        yosys(f"read_verilog -sv {HERE}/maj3.sv; hierarchy -top maj3; proc; simplemap; opt_clean -purge; write_json {out}")
        nl = Netlist(out)
    rows = [t.split("#")[0].strip() for t in path.read_text(encoding="utf-8").split("\n")]
    rows = [t for t in rows if t]
    if any(len(t) != 3 or set(t) - {"0", "1"} for t in rows):
        raise SystemExit("FAIL  每行写三个 0 / 1，依次是 a、b、c")
    faults = all_faults(nl)
    root = collapse(nl, faults)
    hit = first_hits(nl, list(dict.fromkeys(root.values())), [int(t[::-1], 2) for t in rows]) if rows else {}
    miss = [fault_name(nl, f) for f in faults if root[f] not in hit]
    print(f"      {len(rows)} 组输入，测出 {len(faults) - len(miss)} / {len(faults)} 个故障")
    if miss:
        print(f"FAIL  还有 {len(miss)} 个没有测出来，例如 {'、'.join(miss[:3])}")
        return 1
    if len(rows) > 6:
        print(f"FAIL  全部测出来了，但用了 {len(rows)} 组；最少只要 6 组")
        return 1
    print("PASS  pick：全部故障都测得出来，而且一组也不多余")
    return 0


def testpoint(path: Path) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        ref = Path(tmp) / "ref.sv"
        ref.write_text("module gold (input logic [31:0] a, input logic [31:0] b, output logic eq); assign eq = (a == b); endmodule\n"
                       "module gate (input logic [31:0] a, input logic [31:0] b, output logic eq); logic [3:0] tp; eq32 u (.a, .b, .eq, .tp); endmodule\n", encoding="utf-8")
        r = yosys(f"read_verilog -sv {path} {ref}; proc; flatten; opt_clean; miter -equiv -flatten gold gate miter; hierarchy -top miter; sat -verify -prove trigger 0")
        if r.returncode:
            print("FAIL  eq 的功能变了：和 a == b 不等价")
            return 1
        print("      eq 和 a == b 等价（SAT 证明）")
        nl = to_cells(path, "eq32", Path(tmp) / "eq32.json")
    faults = all_faults(nl)
    root = collapse(nl, faults)
    hit = first_hits(nl, list(dict.fromkeys(root.values())), random_vectors(nl, 4096))
    got = sum(1 for f in faults if root[f] in hit)
    pct = 100 * got / len(faults)
    print(f"      4096 组随机输入测出 {got} / {len(faults)} 个故障，{pct:.1f}%")
    print("PASS  testpoint：达到 90%" if pct >= 90 else "FAIL  不到 90%")
    return 0 if pct >= 90 else 1


def slowwdt(path: Path) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        js = Path(tmp) / "w.json"
        r = yosys(f"read_verilog -sv {path}; synth -top wdt -flatten; dfflibmap -liberty {LIB} {DONT}; abc -liberty {LIB} {DONT}; opt_clean -purge; write_json {js}")
        if r.returncode:
            raise SystemExit(f"FAIL  综合没有通过：\n{(r.stdout + r.stderr)[-800:]}")
        r = subprocess.run([sys.executable, "-B", str(HERE / "py/scan.py"), str(js), str(Path(tmp) / "s.json")], capture_output=True, text=True, check=False)
    print(r.stdout.rstrip())
    return r.returncode


def regs31(path: Path) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([sys.executable, "-B", str(ROOT / "tools/netcmp.py"), "--top", "regfile", "--gold", str(ROOT / "cpu/common/regfile.sv"),
                            "--gate", str(path), "--work", str(Path(tmp) / "cmp")], capture_output=True, text=True, check=False)
        if r.returncode:
            print("\n".join("      " + t for t in (r.stdout + r.stderr).strip().split("\n")[-4:]))
            print("FAIL  和原来的寄存器堆不等价：功能变了，或者给寄存器重新编了号（`regs[5]` 里存的还得是 x5，这样两份电路才配得上对）")
            return 1
        print("      功能和原来的寄存器堆等价（ABC 证明）")
        nl = to_cells(path, "regfile", Path(tmp) / "regs.json")
        faults = all_faults(nl)
        root = collapse(nl, faults)
        reps = list(dict.fromkeys(root.values()))
        hit = first_hits(nl, reps, random_vectors(nl, 2048))
        left, q = [f for f in reps if f not in hit], Question(nl)
        with ThreadPoolExecutor(int(os.environ.get("JOBS", 4))) as pool:
            got = list(pool.map(lambda k: solve(nl, q, left[k], 0, Path(tmp) / f"q{k}.cnf"), range(len(left))))
    dead = [f for f, v in zip(left, got) if v == DEAD]
    print(f"      {len(nl.ff):,} 个触发器，面积 {nl.area:,.0f} µm²；{len(faults):,} 个故障里，证明谁也测不出来的有 {len(dead)} 类" + (f"，例如 {'、'.join(fault_name(nl, f) for f in dead[:3])}" if dead else ""))
    if GAVE_UP in got:
        print("FAIL  有的题求解器没有答出来，不能下结论")
        return 1
    ok = len(dead) <= 5                                          # 综合器自己也会留下一两个多余的引脚，那不是 RTL 能管的
    print("PASS  regs31：多余的触发器和它们的读出通路都不在了" if ok else "FAIL  电路里还有多余的东西")
    return 0 if ok else 1


OPS = {"NOT": lambda x: 1 - x[0], "AND": all, "OR": any, "XOR": lambda x: sum(x) % 2, "NAND": lambda x: not all(x), "NOR": lambda x: not any(x)}


def reference(circuit: dict, given: dict, fault: tuple[str, int]) -> list[int]:
    """裁判自己的算法：从输出往回问，问到坏掉的那根线就直接答固定的值。"""
    by_name = {g[0]: g for g in circuit["gates"]}

    def value(line: str) -> int:
        if line == fault[0]:
            return fault[1]
        if line in given:
            return given[line]
        _, op, ins = by_name[line]
        return int(OPS[op]([value(x) for x in ins]))
    return [value(o) for o in circuit["outputs"]]


def myfsim(path: Path) -> int:
    spec = importlib.util.spec_from_file_location("myfsim", path)
    mine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mine)
    rng, checked = random.Random(1), 0
    for trial in range(40):
        ins = [f"i{k}" for k in range(rng.randint(2, 5))]
        lines, gates = list(ins), []
        for k in range(rng.randint(3, 14)):
            op = rng.choice(list(OPS))
            gates.append((f"g{k}", op, [rng.choice(lines)] if op == "NOT" else rng.sample(lines, 2)))
            lines.append(f"g{k}")
        c = {"inputs": ins, "outputs": [lines[-1], rng.choice(lines[len(ins):])], "gates": gates}
        for line in lines:
            for v in (0, 1):
                given = {i: rng.randint(0, 1) for i in ins}
                want, got = reference(c, given, (line, v)), mine.evaluate(c, dict(given), (line, v))
                checked += 1
                if list(got) != want:
                    print(f"      电路 {trial}：{'，'.join(f'{o} = {op}({chr(44).join(x)})' for o, op, x in gates)}")
                    print(f"      输入 {given}，{line} 固定为 {v}，输出 {c['outputs']}")
                    print(f"FAIL  你算出 {list(got)}，应当是 {want}")
                    return 1
    print(f"PASS  myfsim：40 个随机电路、{checked} 次比较，全部一致")
    return 0


if __name__ == "__main__":
    todo = {"pick": pick, "testpoint": testpoint, "slowwdt": slowwdt, "myfsim": myfsim, "regs31": regs31}
    if len(sys.argv) != 3 or sys.argv[1] not in todo:
        print(__doc__)
        sys.exit(2)
    sys.exit(todo[sys.argv[1]](Path(sys.argv[2]).resolve()))
