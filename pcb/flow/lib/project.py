"""KiCad 的工程文件 .kicad_pro（JSON）：设计规则、网络类别。

电路板的规则写在工程文件里，不在 .kicad_pcb 里：只给一个 .kicad_pcb，DRC 用的是 KiCad 的默认值。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from .kicad import OWN

# 普通的低价工艺（两层、四层，外层 1 盎司铜）都做得到，还留一点余量。毫米。
RULES = {
    "min_track_width": 0.127, "min_clearance": 0.127, "min_connection": 0.1,
    "min_through_hole_diameter": 0.2, "min_via_diameter": 0.45, "min_via_annular_width": 0.1,
    "min_hole_to_hole": 0.25, "min_hole_clearance": 0.2, "min_copper_edge_clearance": 0.3,
    "min_text_height": 0.7, "min_text_thickness": 0.1, "min_silk_clearance": 0.0,
    "solder_mask_to_copper_clearance": 0.0, "min_groove_width": 0.0,
    "min_microvia_diameter": 0.2, "min_microvia_drill": 0.1,
    "min_resolved_spokes": 1,                    # 默认要两根散热辐条，QFN 的引脚旁边挤不下
    "max_error": 0.005, "use_height_for_length_calcs": True,
}


def net_class(name: str, track: float, clearance: float, via: float, drill: float) -> dict:
    """一类网络用多宽的线、多大的间距、什么过孔。毫米。"""
    return {"name": name, "track_width": track, "clearance": clearance, "via_diameter": via,
            "via_drill": drill, "microvia_diameter": 0.3, "microvia_drill": 0.1,
            "diff_pair_width": 0.2, "diff_pair_gap": 0.2, "diff_pair_via_gap": 0.25,
            "bus_width": 12, "wire_width": 6, "line_style": 0, "tuning_profile": "",
            "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"}


def write(folder: Path, name: str, classes: list[dict], patterns: list[tuple[str, str]],
          ignore=()) -> Path:
    """classes 里要有一个叫 Default 的；patterns = [(网络名或通配符, 类别)]；ignore 是 DRC 里不查的几条。"""
    last = 2147483647                            # Default 排在最后：别的类别都不管的，才归它
    ranked = [dict(c, priority=last if c["name"] == "Default" else k)
              for k, c in enumerate(classes)]
    pro = {
        "board": {"design_settings": {
            "defaults": {}, "meta": {"version": 2}, "rules": RULES,
            "rule_severities": {rule: "ignore" for rule in ignore},
            "track_widths": [], "via_dimensions": []}},
        "erc": {"erc_exclusions": [], "meta": {"version": 0}, "rule_severities": {}},
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "meta": {"filename": f"{name}.kicad_pro", "version": 3},
        "net_settings": {
            "classes": sorted(ranked, key=lambda c: c["priority"]), "meta": {"version": 5},
            "net_colors": None, "netclass_assignments": None,
            "netclass_patterns": [{"netclass": c, "pattern": p} for p, c in patterns]},
        "pcbnew": {"page_layout_descr_file": ""}, "sheets": [], "text_variables": {},
        "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
    }
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f"{name}.kicad_pro"
    f.write_text(json.dumps(pro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _tables(folder)
    return f


def _tables(folder: Path) -> None:
    """我们自己的库写进工程旁边的清单：在 KiCad 里双击打开工程，也找得到那几个符号和封装。"""
    here = os.path.relpath(OWN, folder).replace(os.sep, "/")
    for table, ext in (("sym", "kicad_sym"), ("fp", "pretty")):
        rows = [f'  (lib (name "{p.stem}") (type "KiCad") (uri "${{KIPRJMOD}}/{here}/{p.name}")'
                f' (options "") (descr "own parts"))\n' for p in sorted(OWN.glob(f"*.{ext}"))]
        (folder / f"{table}-lib-table").write_text(
            f"({table}_lib_table\n  (version 7)\n{''.join(rows)})\n", encoding="utf-8")
