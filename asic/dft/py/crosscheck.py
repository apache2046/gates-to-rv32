"""独立核对故障仿真器：真的把网表改坏，交给 Icarus Verilog 仿真，再和我们自己算的逐格比较。

    python3 py/crosscheck.py build/alu4.json                               全部故障 × 全部输入（输入不超过 11 位时）
    python3 py/crosscheck.py build/exu.json --faults 200 --random 256      抽 200 个故障、256 组随机输入
    python3 py/crosscheck.py build/alu4.json --break nor2_1                故意把我们这边的 nor2_1 算错，看看比较能不能发现

两边没有共用的部分：改网表的是 Yosys，单元的模型是 Yosys 从工艺库翻译出来的 Verilog，仿真的是 Icarus。
"""
from __future__ import annotations

import argparse
import os
import random
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from chip import edit
from fsim import Fault, all_faults, detect, fault_name, pack, random_vectors
from netlist import LIB, PREFIX, Netlist, read_liberty

CHUNK = 48                      # 一次仿真放进几份坏的网表


def sh(cmd: list[str]) -> str:
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False)
    if r.returncode:
        raise SystemExit(f"{cmd[0]} 失败：\n{r.stdout[-2000:]}")
    return r.stdout


def cell_models(work: Path) -> Path:
    """工艺库里每个单元的 Verilog 模型，由 Yosys 从 Liberty 翻译而来。只做一次。"""
    out = work / "cells.v"
    if not out.exists():
        sh(["yosys", "-q", "-p", f"read_liberty -ignore_miss_func -ignore_miss_data_latch {LIB}; write_verilog -noattr {out}"])
    return out


def break_netlist(nl: Netlist, faults: list[Fault], path: Path, work: Path) -> None:
    """让 Yosys 每次改坏一处，写出一份网表 bad0.v、bad1.v ……"""
    script = [f"read_json {path}", f"write_verilog -noattr {work}/good.v", "design -save base"]
    for i, f in enumerate(faults):
        script += ["design -load base", f"cd {nl.top}", *edit(nl, f), "cd ..", f"rename {nl.top} bad{i}", f"write_verilog -noattr {work}/bad{i}.v"]
    (work / "break.ys").write_text("\n".join(script) + "\n", encoding="utf-8")
    sh(["yosys", "-q", str(work / "break.ys")])


def hookup(nl: Netlist, module: str, inst: str, res: str) -> str:
    """例化一份网表：输入都接 v，输出接到 res。"""
    ins: dict[str, list[str]] = {}
    outs: dict[str, int] = {}
    for k, (nm, _) in enumerate(nl.pi):
        ins.setdefault(nm.split("[")[0], []).append(f"v[{k}]")
    for nm, _ in nl.po:
        outs[nm.split("[")[0]] = outs.get(nm.split("[")[0], 0) + 1
    con = [f".{p}({{{', '.join(reversed(bits))}}})" for p, bits in ins.items()]
    at = 0
    for p, w in outs.items():
        con.append(f".{p}({res}[{at + w - 1}:{at}])")
        at += w
    return f"  {module} {inst} ({', '.join(con)});"


def icarus(nl: Netlist, faults: list[Fault], base: int, n_vec: int, work: Path, cells: Path) -> list[int]:
    """好的一份和坏的几十份接同样的输入；每组输入打印一行，说明哪几份的输出和好的不一样。"""
    n, w = len(nl.pi), len(nl.po)
    tb = ["`timescale 1ns/1ps", "module tb;", f"  reg [{n - 1}:0] v, pat [0:{n_vec - 1}]; integer i;",
          f"  wire [{w - 1}:0] g; wire [{len(faults) - 1}:0] d;", hookup(nl, nl.top, "good", "g")]
    for i in range(len(faults)):
        tb += [f"  wire [{w - 1}:0] o{i}; assign d[{i}] = (o{i} !== g);", hookup(nl, f"bad{base + i}", f"u{i}", f"o{i}")]
    tb += [f'  initial begin $readmemb("{work}/pat.txt", pat);', f"    for (i = 0; i < {n_vec}; i = i + 1) begin v = pat[i]; #1; $display(\"%b\", d); end", "  end", "endmodule"]
    src, vvp = work / f"tb{base}.v", work / f"tb{base}.vvp"
    src.write_text("\n".join(tb) + "\n", encoding="utf-8")
    sh(["iverilog", "-g2012", "-s", "tb", "-o", str(vvp), str(cells), str(work / "good.v"), *[str(work / f"bad{base + i}.v") for i in range(len(faults))], str(src)])
    rows = [t for t in sh(["vvp", "-n", str(vvp)]).split("\n") if t]
    assert len(rows) == n_vec and all(set(t) <= {"0", "1"} for t in rows)
    return [sum(1 << k for k, r in enumerate(rows) if r[len(faults) - 1 - i] == "1") for i in range(len(faults))]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("netlist")
    ap.add_argument("--faults", type=int, default=0)
    ap.add_argument("--random", type=int, default=0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--break", dest="wrong")
    a = ap.parse_args()
    path = Path(a.netlist).resolve()
    work = path.parent / f"cross_{path.stem}"
    work.mkdir(exist_ok=True)
    lib = read_liberty()
    if a.wrong:                                                  # 把这个单元的功能取反：故障仿真器从此算错
        pin, expr = next(iter(lib[PREFIX + a.wrong]["out"].items()))
        lib[PREFIX + a.wrong]["out"][pin] = f"!({expr})"
        print(f"故意弄错：故障仿真器里 {a.wrong} 的输出取反")
    nl = Netlist(path, lib)
    faults = all_faults(nl)
    if a.faults:
        faults = sorted(random.Random(a.seed).sample(faults, a.faults))
    vectors = random_vectors(nl, a.random, a.seed) if a.random else list(range(1 << len(nl.pi)))
    t0 = time.time()
    (work / "pat.txt").write_text("\n".join(format(v, f"0{len(nl.pi)}b") for v in vectors) + "\n", encoding="ascii")
    break_netlist(nl, faults, path, work)
    cells = cell_models(path.parent)
    with ThreadPoolExecutor(int(os.environ.get("JOBS", 4))) as pool:
        theirs = [x for part in pool.map(lambda s: icarus(nl, faults[s:s + CHUNK], s, len(vectors), work, cells), range(0, len(faults), CHUNK)) for x in part]

    mask = (1 << len(vectors)) - 1
    good = nl.simulate(pack(vectors, len(nl.pi)), mask)
    diff, where = 0, []
    for f, t in zip(faults, theirs):
        d = bin(detect(nl, good, f, mask) ^ t).count("1")
        diff += d
        if d:
            where.append(f"{fault_name(nl, f)}（{d} 组）")
    seen = sum(bin(x).count("1") for x in theirs)
    print(f"{nl.top}：{len(faults)} 个故障 × {len(vectors)} 组输入 = {len(faults) * len(vectors):,} 格，Icarus 看出故障的有 {seen:,} 格（{time.time() - t0:.0f} s）")
    if diff:
        print(f"FAIL  有 {diff:,} 格和 Icarus 不一致，涉及 {len(where)} 个故障：" + "、".join(where[:4]) + (" ……" if len(where) > 4 else ""))
        return 1
    print("PASS  和 Icarus 的结果每一格都相同")
    return 0


if __name__ == "__main__":
    sys.exit(main())
