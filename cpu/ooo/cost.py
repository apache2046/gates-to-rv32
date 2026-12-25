#!/usr/bin/env python3
"""乱序要付多少面积，时钟慢多少（make cost 调用）。晶体管的数法和双发射那一章相同：Yosys 的 stat -tech cmos，不算只给测试台看的端口。

用法：python3 -B cost.py [--json] [--fresh] [--only area|parts|chain|fpga]
  area   双发射和乱序（ROB 8、16、32 项）打平以后各要多少个晶体管，最长的一条路上有几级门
  parts  默认的尺寸里，每个模块各占多少（保留层次，各综合各的）
  chain  整数 station 单独综合，4 到 32 格：“挑最老的”是一格一格比过去的，最长的路上有几级门
  fpga   双发射和乱序放进同一块 ECP5-85：查找表、触发器、最高频率（3 个种子的中位数）。
         还有最长的那条路：全长多少纳秒，走出整数 station（rs.sv）时已经用了多少。要十分钟左右
结果记在 build/cost.json，源文件没有变就直接用上次的。
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location("dual_cost", ROOT / "cpu/dual/cost.py")
dual = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dual)

mk = re.search(r"^RTL\s*=\s*((?:.*\\\n)*.*)$", (HERE / "Makefile").read_text(encoding="utf-8"), re.M).group(1)
FILES = mk.replace("\\\n", " ").replace("$(COMMON)", "../common").replace("$(DUAL_D)", "../dual").split()
DUAL = [f if f.startswith("..") else f"../dual/{f}" for f in dual.FILES]
CMOS = "dfflegalize -cell $_DFF_P_ x; abc -g cmos; opt_clean -purge; stat -tech cmos"
PARTS = [("取指：队列和 BTB", ["u_iq", "u_btb0", "u_btb1"]), ("译码", ["u_id0", "u_id1"]), ("寄存器堆", ["u_regs"]), ("重命名表", ["u_rat"]), ("整数 station", ["u_rs"]),
         ("乘除 station", ["u_rs_md"]), ("访存队列", ["u_lsq"]), ("两个 ALU", ["u_alu0", "u_alu1"]), ("乘除部件", ["u_md"]), ("CSR", ["u_csr"])]
SIZES = [(8, 4, 4), (16, 8, 8), (32, 16, 16)]            # ROB、整数 station、访存队列


def yosys(script: str) -> str:
    dual.HERE = HERE
    return dual.yosys(script)


def flat(files: list[str], top: str, params: dict) -> dict:
    par = " ".join(f"-chparam {k} {v}" for k, v in params.items())
    out = yosys(f"read_verilog -sv {' '.join(files)}; hierarchy -check -top {top} {par}; rename -top {top}; proc; " + "".join(f"delete -output {top}/w:{n}; " for n in ("ret0", "ret1", "perf"))
                + f"flatten; synth -top {top}; {CMOS}; ltp -noff")
    return {"t": max(dual.transistors(out).values()), "ff": int(re.findall(r"(\d+)\s+\$_DFF_P_", out)[-1]), "levels": int(re.findall(r"Longest topological path in \S+ \(length=(\d+)\)", out)[-1])}


def parts() -> dict:
    out = yosys(f"read_verilog -sv {' '.join(FILES)}; hierarchy -check -top core_ooo; proc; " + "".join(f"delete -output core_ooo/w:{n}; " for n in ("ret0", "ret1", "perf"))
                + "uniquify; opt -full; opt_hier; opt_clean -purge; opt -full; opt_hier; opt_clean -purge; synth -top core_ooo; " + CMOS)
    tree = dual.transistors(out)
    got = {zh: sum(tree.get(f"core_ooo.{i}", 0) for i in inst) for zh, inst in PARTS}
    got["ROB 和其余的控制"] = tree["core_ooo"] - sum(got.values())
    return got


def station(n: int) -> dict:
    out = yosys(f"read_verilog -sv {' '.join(FILES)}; hierarchy -check -top rs -chparam N {n} -chparam ROB {2 * n}; proc; flatten; synth -top rs; {CMOS}; ltp -noff")
    return {"t": max(dual.transistors(out).values()), "levels": int(re.findall(r"Longest topological path in \S+ \(length=(\d+)\)", out)[-1])}


def longest(log: str) -> dict:
    """nextpnr 的报告里，从时钟沿到时钟沿最长的一条路。每一步后面写着这根线在源代码的哪一行。"""
    now = pick = 0.0
    for line in log.split("Critical path report for clock")[-1].split("Critical path report for")[0].split("\n"):
        m = re.match(r"Info:\s+(?:clk-to-q|logic|routing|setup)\s+[\d.]+\s+([\d.]+)\s", line)
        if m:
            now = float(m.group(1))
        elif re.search(r"[\s/]rs\.sv:\d", line):
            pick = now
    return {"mhz": float(re.findall(r"Max frequency for clock.*?: ([\d.]+) MHz", log)[-1]), "ns": now, "pick": pick}


def fpga(core: str) -> dict:
    p = subprocess.run([sys.executable, "-B", "fpga/fpga.py", core, "--files", " ".join(DUAL if core == "dual" else FILES), f"--defs=-DCORE=core_{core}", "--name", f"cost_{core}", "--seeds", "3"],
                       cwd=HERE, env=dual.tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    m = re.search(r"最高频率：([\d.]+) MHz（\d+ 个种子：([\d.、]+)）", p.stdout)
    if p.returncode or not m:
        sys.exit(p.stdout[-1500:])
    used = {zh: int(n) for zh, n in re.findall(r"([^，：\n]+?) (\d+) / \d+", p.stdout.split("\n")[0])}
    paths = [longest((HERE / f"build/ecp5_cost_{core}_s{seed}.log").read_text(encoding="utf-8")) for seed in (1, 2, 3)]
    return {"mhz": float(m.group(1)), "all": [float(x) for x in m.group(2).split("、")], "lut": used["查找表"], "ff": used["触发器"], "paths": sorted(paths, key=lambda x: x["mhz"])}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--only", choices=["area", "parts", "chain", "fpga"], default="")
    a = ap.parse_args()
    store = HERE / "build/cost.json"
    store.parent.mkdir(exist_ok=True)
    old = json.loads(store.read_text(encoding="utf-8")) if store.exists() and not a.fresh else {}

    def get(name: str, files: list[str], make):
        h = hashlib.sha256((ROOT / ".tools/oss-cad-suite/VERSION").read_bytes() + name.encode() + CMOS.encode())
        for f in files:
            h.update((HERE / f).read_bytes())
        k = h.hexdigest()[:20]
        if k not in old:
            old[k] = make()
            store.write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
        return old[k]
    data: dict = {}
    if a.only in ("", "area"):
        rows = [("双发射", get("dual", DUAL, lambda: flat(DUAL, "core_dual", {})))]
        for rob, rs, lsq in SIZES:
            rows.append((f"乱序，ROB {rob} 项", get(f"ooo {rob}", FILES, lambda: flat(FILES, "core_ooo", {"ROB": rob, "RS": rs, "LSQ": lsq}))))
        data["rows"] = [{"name": n, **r} for n, r in rows]
    if a.only in ("", "parts"):
        data["parts"] = get("parts", FILES, parts)
    if a.only in ("", "chain"):
        data["chain"] = [{"n": n, **get(f"rs {n}", ["rs.sv"], lambda n=n: station(n))} for n in (4, 8, 16, 32)]
    if a.only in ("", "fpga"):
        wrap = ["fpga/fpga.py", "../tb/fpga.py"]
        data["fpga"] = {"dual": get("fpga dual", [*DUAL, *wrap, "../dual/tb/depth_top.sv"], lambda: fpga("dual")), "ooo": get("fpga ooo", [*FILES, *wrap, "fpga/depth_top.sv"], lambda: fpga("ooo"))}
    if a.json:
        print(json.dumps(data, ensure_ascii=False))
        return 0
    for r in data.get("rows", []):
        print(f"{r['t']:>10,} 个晶体管  {r['ff']:>6,} 个触发器  最长的路 {r['levels']} 级门   {r['name']}")
    total = sum(data.get("parts", {}).values())
    for zh, n in sorted(data.get("parts", {}).items(), key=lambda x: -x[1]):
        print(f"{n:>10,}  {100 * n / total:5.1f} %  {zh}")
    for r in data.get("chain", []):
        print(f"整数 station {r['n']:>2} 格：{r['t']:>8,} 个晶体管，最长的路 {r['levels']} 级门")
    for zh, r in data.get("fpga", {}).items():
        print(f"ECP5-85 {zh}：查找表 {r['lut']}，触发器 {r['ff']}，最高频率 {r['mhz']:.1f} MHz（{'、'.join(f'{x:.1f}' for x in r['all'])}）")
        if zh == "ooo":
            print("  最长的路：" + "；".join(f"{p['ns']:.1f} ns，走出整数 station 时是 {p['pick']:.1f} ns" for p in r["paths"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
