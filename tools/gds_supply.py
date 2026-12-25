"""电源网格够不够结实：压降和电迁移。只用标准库；计算由 OpenROAD 里的 PDNSim 做。

    python3 tools/gds_supply.py rv32 [--tag run]          照流程的假设：每根电源条从头到尾都接着理想的 1.8 V
    python3 tools/gds_supply.py rv32 --weak               电源只从左下角的一个点进来，其余地方全靠电源条自己传

压降：最远的单元拿到的电压比 1.8 V 低多少。
电迁移：电流长年累月地推着金属原子走，太密的地方会断。规则给每一层定了每微米线宽最多几毫安（写在工艺的技术 LEF 里），
这里把每一段金属的电流和它比，取最紧的一段。
"""
from __future__ import annotations

import csv
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gds import need_final, BUILD, native_env  # noqa: E402
from gds_read import Def, read_def  # noqa: E402
from gds_report import find, say, table  # noqa: E402
from setup_gds import PDK, PDK_ROOT, VENV  # noqa: E402

SC = PDK_ROOT / PDK / "libs.ref" / "sky130_fd_sc_hd"
VOLT = {"VPWR": 1.8, "VGND": 0.0}


def limits() -> dict[str, float]:
    """技术 LEF 里每层金属允许的平均电流密度，毫安每微米。"""
    out, layer = {}, ""
    for x in (SC / "techlef" / "sky130_fd_sc_hd__nom.tlef").read_text().splitlines():
        w = x.split()
        if w[:1] == ["LAYER"]:
            layer = w[1]
        elif w[:2] == ["DCCURRENTDENSITY", "AVERAGE"] and layer.startswith("met"):
            out[layer] = float(w[2])
    return out


def corner_point(d: Def, net: str) -> tuple[float, float]:
    """这个网络最靠左下的一根第 5 层横条的左端，微米。"""
    segs = [s for s in d.snets[net].segs if s.layer == "met5" and not s.via]
    s = min(segs, key=lambda s: (s.y0, min(s.x0, s.x1)))
    return d.um(min(s.x0, s.x1)) + 1.0, d.um(s.y0)


def analyse(run: Path, weak: bool) -> dict[str, dict]:
    out = run.parent / "supply" / (run.name + ("_weak" if weak else ""))
    out.mkdir(parents=True, exist_ok=True)
    odb = find(run, "Odb.CellFrequencyTables")
    odb = next(odb.glob("*.odb")) if odb else next((run / "final" / "odb").glob("*.odb"))
    d = read_def(next((run / "final" / "def").glob("*.def")))
    cmd = ""
    for net, v in VOLT.items():
        src = ""
        if weak:
            x, y = corner_point(d, net)
            (out / f"{net}.src").write_text(f"{x},{y},1.6,{v}\n")          # x、y、边长、电压
            src = f"-vsrc {{{out / f'{net}.src'}}}"
        cmd += f"set_pdnsim_net_voltage -net {net} -voltage {v}\nanalyze_power_grid -net {net} -voltage_file {{{out / f'{net}.csv'}}} -enable_em -em_outfile {{{out / f'{net}_em.csv'}}} {src}\n"
    tcl = out / "supply.tcl"
    tcl.write_text(f"""read_liberty {{{SC / 'lib' / 'sky130_fd_sc_hd__tt_025C_1v80.lib'}}}
read_db {{{odb}}}
read_sdc {{{next((run / 'final' / 'sdc').glob('*.sdc'))}}}
set_propagated_clock [all_clocks]
read_spef {{{next((run / 'final' / 'spef' / 'nom').glob('*.spef'))}}}
{cmd}exit
""")
    r = subprocess.run([str(VENV / "bin" / "openroad"), "-exit", "-threads", "2", "-no_splash", str(tcl)], env=native_env(2), cwd=out, capture_output=True, text=True)
    text = r.stdout + r.stderr
    if r.returncode or "IR report" not in text:
        sys.exit("OpenROAD 出错：\n" + text[-1800:])
    res = {}
    for net, blk in zip(VOLT, text.split("IR report")[1:]):
        g = lambda k, blk=blk: float(re.search(rf"^{k}\s*:\s*([\d.e+-]+)", blk, re.M)[1])                 # noqa: E731
        res[net] = {"power": g("Total power"), "worst": g("Worstcase IR drop"), "avg": g("Average IR drop"), "em": out / f"{net}_em.csv"}
    return res


def crowded(run: Path, res: dict[str, dict]) -> list[list[str]]:
    """每一层里电流最密的那一段：电流 ÷ 线宽，和允许的上限比。两头不在同一层的是通孔，不在这里算。"""
    d = read_def(next((run / "final" / "def").glob("*.def")))
    width = {}
    for net in VOLT:
        for s in d.snets[net].segs:
            if not s.via and s.w > 0:
                width[s.layer] = min(width.get(s.layer, 1e9), d.um(s.w))
    top: dict[str, tuple[float, str, float, float]] = {}
    for net, r in res.items():
        for e in csv.DictReader(open(r["em"])):
            ly, i = e["Node0 Layer"], abs(float(e["Current"])) * 1e3
            if ly == e["Node1 Layer"] and ly in width and i > top.get(ly, (0,))[0]:
                top[ly] = (i, net, float(e["Node0 X location"]), float(e["Node0 Y location"]))
    lim = limits()
    return [[f"第 {ly[-1]} 层", f"{width[ly]:.2f}", f"{i:.3f}", f"{i / width[ly]:.3f}", f"{lim[ly]:g}", f"{i / width[ly] / lim[ly] * 100:.1f}%", f"{net} ({x:.0f}, {y:.0f})"]
            for ly, (i, net, x, y) in sorted(top.items())]


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    tag = argv[argv.index("--tag") + 1] if "--tag" in argv else "run"
    need_final(argv[0], tag)
    res = analyse(BUILD / argv[0] / tag, "--weak" in argv)
    print("电源只从左下角的一个点进来" if "--weak" in argv else "每根电源条从头到尾都接着理想的电源")
    for net, r in res.items():
        print(f"  {net}：最多{'低' if VOLT[net] else '高'} {r['worst'] * 1e3:.3f} mV（1.8 V 的 {r['worst'] / 1.8 * 100:.3f}%），平均 {r['avg'] * 1e3:.3f} mV")
    print("电流最密的地方：")
    rows = crowded(BUILD / argv[0] / tag, res)
    print("\n".join("  " + x for x in table(["金属", "线宽 µm", "电流 mA", "mA/µm", "上限", "用掉", "在哪"], rows).splitlines()))
    say("功耗按典型 corner、每个输入十拍翻转一次算。只算了金属条，没有算通孔。", indent="  ")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
