"""签核：真的单元版图放进去以后，查完整的设计规则（Magic 一遍，KLayout 再一遍），再从版图提取网表和要做的网表比（Netgen）。

两个检查器读的是同一份 GDS。只信一个不够：Magic 不看 npc 这一层；它写 GDS 时自己补的小块也会出错，要先去掉（见 decks.py）。

    python3 signoff.py add32_mine …          asic/hand/build/pnr/ 里的目录名
    r = check("add32_mine")                  {"drc": 0, "lvs": True, "devices": 271, "magic": 0, "klayout": [], "xor": {}, …}
                                             drc 是全部加起来：Magic 的处数、KLayout 的条数、和 KLayout 自己拼的版图不一样的层数

只有每行的电源轨、没有竖着的电源条时，各行的电源在这一块的外面才接到一起：比对前把同名的轨当成相连。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import decks  # noqa: E402
import pnr  # noqa: E402
from gds import native_env  # noqa: E402

STREAM = """drc off
crashbackups disable
locking disable
gds rescale false
gds noduplicates true
gds readonly true
gds read {gds}
{more_gds}{lefs}
load (NEWCELL)
lef read {tlef}
def read out.def
load top
select top cell
gds nodatestamp yes
gds write top.gds
quit -noprompt
"""
RULES = """crashbackups disable
locking disable
units internal
gds noduplicates true
gds readonly true
gds maskhints true
gds read top.gds
magic::suspendall
load top
select top cell
drc euclidean on
drc style drc(full)
drc check
set n 0
foreach {why boxes} [drc listall why] { puts "WHY [llength $boxes] $why"; incr n [llength $boxes] }
puts "DRCCOUNT $n"
quit -noprompt
"""
EXTRACT = """drc off
crashbackups disable
locking disable
lef read {tlef}
{lefs}
def read out.def
{spice}
load top -dereference
extract do local
extract no capacitance
extract no coupling
extract no resistance
extract no adjust
extract
ext2spice lvs
ext2spice -o top.spice top.ext
quit -noprompt
"""


def magic(d: Path, name: str, text: str, limit: int = 3600) -> str:
    (d / f"{name}.tcl").write_text(text, encoding="utf-8")
    rc = pnr.pdk() / "libs.tech/magic/sky130A.magicrc"
    env = native_env(2) | {"PDK_ROOT": str(pnr.pdk().parent), "PDK": "sky130A"}
    with open(d / f"{name}.log", "w", encoding="utf-8") as f:
        subprocess.run(["magic", "-dnull", "-noconsole", "-rcfile", str(rc), f"{name}.tcl"], cwd=d, env=env, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, timeout=limit)
    return (d / f"{name}.log").read_text(encoding="utf-8", errors="replace")


def check(name: str, top: str | None = None, more_lef=(), more_gds=(), more_spice=(), hollow=()) -> dict:
    """more_*：自己画的单元或者宏的文件。hollow：SRAM 宏的名字，跑 KLayout 的规则时先掏空；别的检查照样看整个版图。"""
    d = pnr.OUT / name if not Path(name).is_absolute() else Path(name)
    top = top or re.search(r"^link_design (\S+)", (d / "run.tcl").read_text(encoding="utf-8"), re.M)[1]
    tlef, ref = next((pnr.ref() / "techlef").glob("*__nom.tlef")), pnr.ref()
    lefs = "\n".join(f"lef read {f}" for f in [*sorted((ref / "lef").glob("*.lef")), *more_lef])
    spice = "\n".join(f"readspice {f}" for f in [ref / "spice/sky130_fd_sc_hd.spice", *more_spice])
    named = lambda t: re.sub(r"\btop(\.gds|\.spice|\.ext)?\b(?! cell)", lambda m: top + (m[1] or ""), t)
    magic(d, "stream", named(STREAM).format(gds=ref / "gds/sky130_fd_sc_hd.gds", more_gds="".join(f"gds read {f}\n" for f in more_gds), lefs=lefs, tlef=tlef))
    gds = d / f"{top}.gds"
    pieces = decks.plain(gds)
    other = decks.witness(gds, d / "out.def", [tlef, *sorted((ref / "lef").glob("*.lef")), *more_lef], [ref / "gds/sky130_fd_sc_hd.gds", *more_gds], next((pnr.pdk() / "libs.tech/klayout").rglob("sky130A.map")))
    second = decks.errors(gds, hollow)
    log = magic(d, "rules", named(RULES))
    n, why = re.search(r"DRCCOUNT (\d+)", log), re.findall(r"^WHY (.*)", log, re.M)
    rows = [int(x) for x in re.findall(r"^ROW \S+ \S+ \d+ (\d+) ", (d / "out.def").read_text(encoding="utf-8"), re.M)]
    strapped = "add_pdn_connect -grid g -layers {met1 met4}" in (d / "run.tcl").read_text(encoding="utf-8")
    rails = "" if strapped else "select top cell\n" + "\n".join(f"box 4.0um {(y / 1000):.3f}um 4.4um {(y / 1000):.3f}um\nlabel {'VPWR' if k % 2 else 'VGND'} c met1\nselect area label\nport make"
                                                               for k, y in enumerate(sorted(set(rows)) + [max(rows) + 2720])) + "\n"
    magic(d, "extract", named(EXTRACT).format(lefs=lefs, tlef=tlef, spice=spice).replace(f"load {top} -dereference\n", f"load {top} -dereference\n{rails}"))
    sp = d / f"{top}.spice"
    text = sp.read_text(encoding="utf-8") if sp.exists() else ""
    head = re.search(rf"^\.subckt {re.escape(top)} .*?(?=\n[^+])", text, re.M | re.S)
    if head and not strapped:
        text = text.replace(head[0], re.sub(r"\s+(VPWR|VGND)_uq\d+", "", head[0]))
        sp.write_text(re.sub(r"\b(VPWR|VGND)_uq\d+\b", r"\1", text), encoding="utf-8")
    (d / "lvs.tcl").write_text(f'lvs "{top}.spice {top}" "pg.v {top}" {pnr.pdk() / "libs.tech/netgen/sky130A_setup.tcl"} lvs.rpt -blackbox\nquit\n', encoding="utf-8")
    (d / "lvs.rpt").unlink(missing_ok=True)
    with open(d / "netgen.log", "w", encoding="utf-8") as f:
        subprocess.run(["netgen", "-noconsole", "-batch", "source", "lvs.tcl"], cwd=d, env=native_env(2), stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, timeout=3600)
    rpt = (d / "lvs.rpt").read_text(encoding="utf-8", errors="replace") if (d / "lvs.rpt").exists() else ""
    odd = {x.split()[0].strip("(") for x in re.findall(r"^.*\(no matching.*$", rpt, re.M)} - {"VPWR", "VGND"}             # Verilog 的顶层没有写电源端口
    k = re.search(r"Number of devices: (\d+)\s*\|Number of devices: (\d+)", rpt)
    why += second + [f"和 KLayout 自己拼的版图不一样：{k} 层 {v[0]} 处，{v[1]} µm²" for k, v in other.items()]
    r = {"name": d.name, "drc": int(n[1]) + len(second) + len(other) if n else None, "magic": int(n[1]) if n else None, "klayout": second, "xor": other, "pieces": pieces, "why": why[:8], "lvs": bool(re.search(r"(Circuits|Netlists) match uniquely", rpt) and not odd and k and k[1] == k[2]), "devices": int(k[1]) if k else 0}
    (d / "signoff.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    return r


if __name__ == "__main__":
    bad = 0
    for x in sys.argv[1:]:
        r = check(x)
        ok = r["drc"] == 0 and r["lvs"]
        bad += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {r['name']:<40}设计规则 {r['drc']} 处，版图和网表{'一致' if r['lvs'] else '不一致'}（{r['devices']} 个器件）" + ("" if ok else "\n      " + "\n      ".join(r["why"])))
    sys.exit(bool(bad))
