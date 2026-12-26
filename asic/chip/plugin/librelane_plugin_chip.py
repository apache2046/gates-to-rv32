"""LibreLane 的插件：给整芯片流程补上收尾的几步，另外绕开综合里的一个错误。

LibreLane 启动时会找名字以 librelane_plugin_ 开头的模块，把里面登记的步骤收进来，配置文件里就能用它们的名字了（见 chip.yaml）。
收尾的每一步都只是去跑 asic/chip/ 里的一个脚本；同一个脚本也可以单独拿来用，不经过 LibreLane。
"""
from __future__ import annotations

import csv
import os
import re
import sys
from pathlib import Path as P

import klayout.db as kdb
from librelane.common import Path
from librelane.state import DesignFormat, State
from librelane.steps import Magic, OpenROAD, Step, Yosys

CHIP = P(__file__).resolve().parents[1]


@Step.factory.register()
class Synthesis(Yosys.Synthesis):
    """和原来的综合一样，只少做一步状态机的重新编码；为什么，见 synth.py。"""

    id = "Chip.Synthesis"

    def get_script_path(self):
        return str(CHIP / "plugin" / "synth.py")


@Step.factory.register()
class IRDrop(OpenROAD.IRDropReport):
    """内核电源网格上的电压降。和 LibreLane 自带的那一步比，两处不同：

    电从哪里来：不另外说明，OpenROAD 就把每一个 VDD 打线焊盘都当成理想的 1.2 V。可是 29 号脚在板子上隔着 100 Ω，指望不上它。
    哪几个算数，看 gen/ring.csv 里“板子上叫什么”那一列：+1V2 才算，+1V2_PLL 不算。
    电到哪里去：IO 单元内部耗的电，几乎全在 3.3 V 那一边。单元库里每一份都写明了是哪根电源出的，OpenROAD 却全算在 1.2 V 头上。
    所以给它一份另外的库，只留下 1.2 V 出的那些。"""

    id = "Chip.IRDrop"
    name = "IR Drop (real supply pads)"
    inputs = [*OpenROAD.IRDropReport.inputs, DesignFormat.DEF]

    def core_side(self, lib: P) -> Path:
        block = re.compile(r"^( +)(?:leakage_power|internal_power) \(\) \{\n(?:(?!\1\}).*\n)*?\1\}\n", re.M)
        text = block.sub(lambda m: "" if "related_pg_pin : iovdd;" in m[0] else m[0], lib.read_text(encoding="utf-8"))
        out = P(self.step_dir) / lib.name
        out.write_text(text, encoding="utf-8")
        return Path(out)

    def run(self, state_in, **kwargs):
        text = P(str(state_in[DesignFormat.DEF])).read_text(encoding="utf-8")
        with open(CHIP / "gen" / "ring.csv", encoding="utf-8", newline="") as f:
            pads = list(csv.DictReader(f))
        half, files = float(self.config["PAD_BONDPAD_WIDTH"]) / 2, {}
        for net, board, volt in (("VDD", "+1V2", 1.2), ("VSS", "GND", 0)):
            where = [re.search(rf"- IO_BOND_{p['inst']} \S+ \+ \w+ \( (\d+) (\d+) \)", text) for p in pads if (p["net"], p["board"]) == (net, board)]
            files[net] = P(self.step_dir) / f"source-{net}.csv"
            files[net].write_text("".join(f"{int(m[1]) / 1000 + half:g},{int(m[2]) / 1000 + half:g},20,{volt}\n" for m in where), encoding="utf-8")
        libs = {corner: [self.core_side(P(str(x))) for x in xs] for corner, xs in self.config["PAD_LIBS"].items()}
        self.config = self.config.copy(VSRC_LOC_FILES={k: Path(v) for k, v in files.items()}, PAD_LIBS=libs)
        views, metrics = super().run(state_in, **kwargs)
        report = (P(self.step_dir) / "irdrop.rpt").read_text(encoding="utf-8")
        for net, watt, drop in re.findall(r"Net +: (\w+).*?Total power +: (\S+) W.*?Worstcase IR drop: (\S+) V", report, re.S):
            metrics[f"chip__ir_drop__net:{net}"] = float(drop)
            metrics["chip__core_power"] = float(watt)
        return views, metrics


METALS = (8, 10, 30, 50, 67, 126, 134)          # Metal1 到 Metal5，TopMetal1、TopMetal2 在 GDS 里的层号


@Step.factory.register()
class MagicDRC(Magic.DRC):
    """Magic 的 DRC，改了两处：只查金属和过孔（它叫 drc(routing)）；IO 单元、打线焊盘、SRAM 宏里面只留金属。

    原样全查，一颗几乎空着的芯片半个小时也查不完，时间都花在 IO 单元里成千上万个过孔上。改过以后不到一分钟。PDK 的说明
    （libs.tech/magic/README.md）也这样建议：大的数字版图用 drc(routing)，最后定案以 KLayout 的规则文件为准。那一遍由 Chip.DRC 来做，
    每一个单元、每一条规则都查。"""

    id = "Chip.MagicDRC"
    name = "DRC (Magic, metal layers)"

    def get_script_path(self):
        text = P(super().get_script_path()).read_text(encoding="utf-8")
        assert text.count("drc style drc(full)") == 1, "LibreLane 的 drc.tcl 变了"
        out = P(self.step_dir) / "drc_routing.tcl"
        out.write_text(text.replace("drc style drc(full)", "drc style drc(routing)"), encoding="utf-8")
        return str(out)

    def run(self, state_in, **kwargs):
        lefs = [*(self.config["PAD_LEFS"] or []), *(self.config["EXTRA_LEFS"] or []), *(x for m in (self.config["MACROS"] or {}).values() for x in m.lef)]
        given = {n for f in lefs for n in re.findall(r"^MACRO (\S+)", P(f).read_text(encoding="utf-8"), re.M)}
        ly = kdb.Layout(True)
        ly.read(str(state_in[DesignFormat.GDS]))
        for cell in [c for c in ly.each_cell() if c.name in given]:
            metal = {n: kdb.Region(cell.begin_shapes_rec(ly.layer(n, 0))).merged() for n in METALS}
            cell.prune_subcells()
            cell.clear()
            for n, r in metal.items():
                cell.shapes(ly.layer(n, 0)).insert(r)
        out, how = P(self.step_dir) / "metal_only.gds", kdb.SaveLayoutOptions()
        how.set_format_from_filename(str(out))
        how.gds2_max_vertex_count = 4000                           # 一个多边形的顶点再多，就超出 GDS 格式原来的规定了
        ly.write(str(out), how)
        return super().run(State(state_in, overrides={DesignFormat.GDS: Path(out)}), **kwargs)


class Script(Step):
    """跑一个脚本：第一个参数是现在的 GDS，第二个（要写新版图的话）是写到哪里。"""

    inputs = [DesignFormat.GDS]
    outputs = [DesignFormat.GDS]
    config_vars = []
    script: list[str] = []

    def extra(self) -> list[str]:
        return []

    def run(self, state_in, **kwargs):
        kwargs, env = self.extract_env(kwargs)
        env |= {"PDK_ROOT": self.config["PDK_ROOT"], "PDK": self.config["PDK"]}
        out = os.path.join(self.step_dir, f"{self.config['DESIGN_NAME']}.gds")
        files = [state_in[DesignFormat.GDS]] + ([out] if self.outputs else [])
        r = self.run_subprocess([sys.executable, "-B", CHIP / self.script[0], *self.script[1:], *files, *self.extra()], env=env, **kwargs)
        return ({DesignFormat.GDS: Path(out)} if self.outputs else {}), r["generated_metrics"]


@Step.factory.register()
class SealRing(Script):
    id = "Chip.SealRing"
    name = "Seal Ring (PCell)"
    script = ["pcell.py", "sealring"]

    def extra(self):
        return [str(self.config["DIE_AREA"][2]), str(self.config["DIE_AREA"][3])]


@Step.factory.register()
class Filler(Script):
    id = "Chip.Filler"
    name = "Metal Fill (Magic)"
    script = ["finish.py", "fill"]


@Step.factory.register()
class DRC(Script):
    id = "Chip.DRC"
    name = "DRC (IHP rule files)"
    outputs = []
    script = ["drc.py", "--time"]

    def extra(self):
        return ["--out", os.path.join(self.step_dir, "drc.lyrdb")]


@Step.factory.register()
class Antenna(DRC):
    id = "Chip.Antenna"
    name = "Antenna (IHP rule file)"
    script = ["drc.py", "--antenna", "--time"]


@Step.factory.register()
class ExtraDRC(Script):
    id = "Chip.ExtraDRC"
    name = "DRC (IHP extra rule set)"
    outputs = []
    script = ["extra.py", "--time"]


@Step.factory.register()
class Probe(Script):
    id = "Chip.Probe"
    name = "Continuity between Bond Pads"
    outputs = []
    script = ["finish.py", "probe"]


@Step.factory.register()
class Density(Script):
    id = "Chip.Density"
    name = "Density Check"
    outputs = []
    script = ["finish.py", "density"]
