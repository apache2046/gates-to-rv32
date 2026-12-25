"""一批芯片：把清单上的每一个故障都真的做成一颗坏芯片，再加一颗好的，交给两种测试各测一遍。

    python3 py/lot.py build/wdt8_scan.json build/wdt8.scan build/cells.v

    功能测试  tb_wdt.sv：像用户那样用它，看行为对不对
    扫描测试  tb_scan.sv：测试机照着向量文件测
两种测试都由 Icarus 仿真，网表由 Yosys 改坏，和我们自己写的故障仿真器无关。
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from chip import edit
from fsim import Fault, all_faults, fault_name
from netlist import Netlist


def passes(files: list[str], top: str, defs: list[str], exe: Path, plus: list[str]) -> bool:
    """编译、仿真一次；测试台打印 PASS 而且正常退出，才算这颗芯片通过。"""
    c = subprocess.run(["iverilog", "-g2012", *defs, "-s", top, "-o", str(exe), *files], capture_output=True, text=True, check=False)
    if c.returncode:
        raise SystemExit(f"编译失败：\n{c.stderr[-1500:]}")
    r = subprocess.run(["vvp", "-n", str(exe), "+nodump", *plus], capture_output=True, text=True, check=False, cwd=exe.parent)
    return r.returncode == 0 and "PASS" in r.stdout


def on_chain(nl: Netlist, f: Fault) -> bool:
    """故障坏在 scan chain 自己的路上：触发器的 SCD、SCE 引脚，或者 scan_in、scan_en 这两根线。"""
    return nl.pins[f.gate][f.pin] in ("SCD", "SCE") if f.gate >= 0 else nl.name[f.net] in ("scan_in", "scan_en")


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    path, pat, cells = (Path(x).resolve() for x in sys.argv[1:4])
    nl = Netlist(path)
    faults = all_faults(nl)
    count = sum(1 for t in pat.read_text(encoding="ascii").split("\n") if t)
    here = Path(__file__).resolve().parents[1]
    t0 = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "build").mkdir()
        script = [f"read_json {path}", "design -save base", f"write_verilog -noattr {work}/c0.v"]
        for i, f in enumerate(faults):
            script += ["design -load base", f"cd {nl.top}", *edit(nl, f), "cd ..", f"write_verilog -noattr {work}/c{i + 1}.v"]
        (work / "lot.ys").write_text("\n".join(script) + "\n", encoding="utf-8")
        subprocess.run(["yosys", "-q", str(work / "lot.ys")], check=True)

        def test(i: int) -> tuple[bool, bool]:
            box = work / f"t{i}"
            (box / "build").mkdir(parents=True)
            chip = [str(cells), str(work / f"c{i}.v")]
            return (passes(chip + [str(here / "tb_wdt.sv")], "tb_wdt", ["-DSCAN"], box / "f.vvp", []),
                    passes(chip + [str(here / "tb_scan.sv")], "tb_scan", [f"-DCHAIN={len(nl.ff)}", f"-DCOUNT={count}"], box / "s.vvp", [f"+pat={pat}"]))
        with ThreadPoolExecutor(4) as pool:
            got = list(pool.map(test, range(len(faults) + 1)))
    good, bad = got[0], got[1:]
    print(f"一批 {len(got)} 颗：1 颗好的，{len(bad)} 颗各有一个缺陷（{time.time() - t0:.0f} s）")
    ok = all(good)
    for k, name in enumerate(("功能测试", "扫描测试")):
        lost = [f for f, g in zip(faults, bad) if g[k]]
        slip = [fault_name(nl, f) for f in lost]
        print(f"  {name}：好的一颗{'放行' if good[k] else '误杀'}，坏的挑出 {len(bad) - len(slip)} 颗，漏掉 {len(slip)} 颗" + (f"，例如 {'、'.join(slip[:4])}" if slip else ""))
        if lost:
            print(f"            漏掉的里面，坏在 scan chain 自己那条路上的有 {sum(on_chain(nl, f) for f in lost)} 颗")
        if k == 1:
            ok = ok and not slip
    print("PASS  扫描测试没有漏掉一颗" if ok else "FAIL  扫描测试有漏网的，或者误杀了好芯片")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
