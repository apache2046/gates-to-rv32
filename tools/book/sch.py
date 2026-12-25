"""RTL → schematic: run Yosys, hand the JSON netlist to netlistsvg, then restyle
the SVG so it follows the page theme.  Every schematic in the book is produced
this way from the lab sources.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from env import ROOT, tool_env  # noqa: E402

OUT = ROOT / "build" / "sch"

# What Yosys does before the netlist is drawn.  {files} and {top} are filled in.
SCRIPTS = {
    # closest to the source text: processes become muxes / flip-flops, nothing is optimised away
    "rtl": "read_verilog -sv {files}; hierarchy -check -top {top}; proc; opt_clean -purge",
    # after word-level clean-up (constant folding, width reduction)
    "opt": "read_verilog -sv {files}; hierarchy -check -top {top}; proc; flatten; opt -purge; wreduce; opt_clean -purge",
    # keep sub-module instances as boxes
    "hier": "read_verilog -sv {files}; hierarchy -check -top {top}; proc; opt_clean -purge",
    # generic gates
    "gates": "read_verilog -sv {files}; hierarchy -check -top {top}; synth -flatten; abc -g AND,OR,XOR,MUX; opt_clean -purge",
    "nand": "read_verilog -sv {files}; hierarchy -check -top {top}; synth -flatten; abc -g NAND; opt_clean -purge",
    # iCE40 primitives (4-input LUTs, carry cells, flip-flops)
    "ice40": "read_verilog -sv {files}; synth_ice40 -top {top} -flatten; opt_clean -purge",
}
KIND = {"mux": "mux", "dff": "dff", "dffn": "dff", "inputExt": "port", "outputExt": "port", "constant": "const",
        "generic": "generic", "split": "sj", "join": "sj"}
for _t in ("add", "sub", "eq", "ge", "gt", "le", "lt"):
    KIND[_t] = "op"
for _t in ("and", "nand", "not", "or", "reduce_nor", "reduce_nxor", "reduce_xor"):
    KIND[_t] = "gate"


def restyle(svg: str) -> str:
    """Drop netlistsvg's own colours and bookkeeping attributes; tag each cell with data-k."""
    svg = re.sub(r"<style>.*?</style>", "", svg, flags=re.S)
    svg = re.sub(r'<g s:type="([^"]+)"', lambda m: f'<g data-k="{KIND.get(m.group(1), "generic")}"', svg)
    svg = re.sub(r"\s*<s:alias[^>]*/>", "", svg)
    svg = re.sub(r'\s*<g s:x="[^"]*" s:y="[^"]*" s:pid="[^"]*"\s*/>', "", svg)
    svg = re.sub(r'\s(?:s:[\w-]+|xmlns:s|xmlns:xlink|id)="[^"]*"', "", svg)
    svg = re.sub(r'\sclass="(?:cell_|net_)[^"]*"', "", svg)                      # per-net / per-cell classes are unused
    svg = re.sub(r'class="(nodelabel|inputPortLabel|splitjoinBody) (?:cell_|net_)[^"]*"', r'class="\1"', svg)
    svg = re.sub(r"(\d+\.\d{2})\d+", r"\1", svg)
    m = re.search(r'<svg[^>]*\swidth="([\d.]+)"[^>]*\sheight="([\d.]+)"', svg)
    w, h = float(m.group(1)), float(m.group(2))
    svg = re.sub(r"<svg[^>]*>", f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}" width="{w:g}" height="{h:g}" role="img">', svg, count=1)
    return re.sub(r">\s+<", "><", svg).strip()


def schematic(files: list[str], top: str, mode: str = "rtl", script: str | None = None, scale: float = 1.0) -> tuple[str, str]:
    """Return (svg, yosys_script).  `files` are paths relative to the project root."""
    paths = [ROOT / f for f in files]
    recipe = (script or SCRIPTS[mode]).format(files=" ".join(str(p) for p in paths), top=top)
    key = hashlib.sha256((recipe + "".join(p.read_text(encoding="utf-8") for p in paths)).encode()).hexdigest()[:16]
    OUT.mkdir(parents=True, exist_ok=True)
    cached = OUT / f"{top}-{mode}-{key}.svg"
    shown = (script or SCRIPTS[mode]).format(files=" ".join(Path(f).name for f in files), top=top)
    if not cached.exists():
        js = OUT / f"{top}-{key}.json"
        raw = OUT / f"{top}-{key}.raw.svg"
        env = tool_env()
        r = subprocess.run(["yosys", "-q", "-p", f"{recipe}; write_json {js}"], env=env, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f"yosys 失败（{top}）：\n{(r.stdout + r.stderr)[-1500:]}")
        r = subprocess.run(["netlistsvg", str(js), "-o", str(raw)], env=env, capture_output=True, text=True)
        if r.returncode or not raw.exists():
            raise RuntimeError(f"netlistsvg 失败（{top}）：\n{(r.stdout + r.stderr)[-1500:]}")
        cached.write_text(restyle(raw.read_text(encoding="utf-8")), encoding="utf-8")
        js.unlink()
        raw.unlink()
    svg = cached.read_text(encoding="utf-8")
    svg = svg.replace(' style="fill:#000; stroke:none"', "").replace(' style="fill:#000"', ' class="splitjoinBody"')      # 写死的黑色在深色主题里看不见
    if scale != 1.0:
        m = re.search(r'width="([\d.]+)" height="([\d.]+)"', svg)
        svg = svg.replace(m.group(0), f'width="{float(m.group(1)) * scale:g}" height="{float(m.group(2)) * scale:g}"', 1)
    return svg, shown
