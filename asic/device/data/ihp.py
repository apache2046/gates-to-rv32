#!/usr/bin/env python3
"""data/ihp_*.csv 是怎样来的：从 IHP 公开的测量文件里挑出这一章用到的曲线，抄成 CSV。
做实验不需要运行它。

    python3 data/ihp.py      下载 24 个原始文件（约 1.5 MB）到 build/ihp/，重新生成七份 CSV

原始文件是测量软件 IC-CAP 的 MDM 格式，纯文本：前面写着怎样加电压，后面是一段段的表格。
想看别的尺寸，照着改下面的清单就行。
"""
from __future__ import annotations

import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE.parent / "build" / "ihp"
COMMIT = "e73adb4045731ddec21634146d536380057f6a26"
BASE = f"https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/{COMMIT}/"
FOLDER = "ihp-sg13g2/libs.doc/meas/MOS/"
LENGTHS = {0.12: "0u12_S540_1", 0.13: "0u13_S540_2", 0.14: "0u14_S540_3", 0.15: "0u15_S540_4",
           0.18: "0u18_S540_5", 0.5: "0u5_S541_1", 1.2: "1u2_S541_2", 2.0: "2u0_S541_3",
           5.0: "5u0_S541_4", 10.0: "10u0_S541_5"}
TEMPS = {-40: "233K", 27: "300K", 70: "343K", 125: "398K"}


def fetch(name: str) -> str:
    f = RAW / name
    if not f.exists():
        RAW.mkdir(parents=True, exist_ok=True)
        kind = "SG13_pmosXm1Y3/" if "pmos" in name else "SG13_nmosXm1Y3/"
        url = BASE + FOLDER + kind + urllib.parse.quote(name, safe="~")
        direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with direct.open(url, timeout=60) as r:
            f.write_bytes(r.read())
    return f.read_text(encoding="latin-1")


def pick(name: str, **fixed: float) -> dict:
    """文件里分成许多段，每段先写固定不变的电压，再是一张表。返回要的那一段：{列名: 一列数}。"""
    for body in re.findall(r"BEGIN_DB\n(.*?)END_DB", fetch(name + ".mdm"), re.S):
        held = {k: float(v) for k, v in re.findall(r"ICCAP_VAR (\S+)\s+(\S+)", body)}
        if all(abs(held[k] - v) < 1e-6 for k, v in fixed.items()):
            rows = [t.split() for t in body.splitlines() if t.strip() and "ICCAP_VAR" not in t]
            return {k.lstrip("#"): [float(r[i]) for r in rows[1:]] for i, k in enumerate(rows[0])}
    raise SystemExit(f"{name} 里没有 {fixed} 这一段")


def gate(length: float, vd: float, temp: int = 27, vb: float = 0) -> dict:
    """宽 10 微米的 N 管：漏压、衬底电压固定，扫栅压。"""
    return pick(f"SG13_nmos~W10u0_L{LENGTHS[length]}~dc_idvg~{TEMPS[temp]}", vb=vb, vd=vd)


def write(name: str, note: str, cols: dict[str, list[float]]) -> None:
    rows = [f"# {note}", f"# 来源：IHP-Open-PDK 提交 {COMMIT[:12]}，libs.doc/meas/MOS，Apache-2.0；"
            "挑选和换格式由 data/ihp.py 完成", ",".join(cols)]
    rows += [",".join(f"{v:.5g}" for v in r) for r in zip(*cols.values())]
    (HERE / name).write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"{name:<18} {len(cols)} 列 {len(rows) - 3} 行")


def main() -> int:
    hot = {t: pick(f"SG13_nmos~Diode_area_fwd_S350B_1~di_bd_area~{k}") for t, k in TEMPS.items()}
    write("ihp_diode.csv", "N+ / P 阱二极管，37500 um2。第一列是正向电压（V），其余是四个温度（摄氏度）下的电流（A）",
          {"V": [-v + 0.0 for v in hot[27]["vd"]],
           **{str(t): [-i for i in c["ib"]] for t, c in hot.items()}})
    c = pick("SG13_nmos~CJBDarea_S350B_1~c_bd_area~300K")
    write("ihp_junction.csv", "同一个结的电容（F），27 摄氏度，37500 um2。电压是 P 区对 N 区，负的是反向",
          {"V": c["vb"], "C": c["cbd"]})
    c = pick("SG13_nmos~Cox_S346K_3~c_oxide~300K")
    write("ihp_moscap.csv", "MOS 电容（F），27 摄氏度，三块 160 x 250 um 并联，周围没有源极和漏极。电压是栅极对衬底",
          {"Vg": [-v + 0.0 for v in c["vg"]], "C": c["cox"]})
    vg = gate(10.0, 0.05)["vg"]
    cols = {f"L{ln:g} Vd{vd:g}": gate(ln, vd)["id"] for ln in LENGTHS for vd in (0.05, 1.2)}
    write("ihp_nmos.csv", "十只 N 管，宽都是 10 um，27 摄氏度，衬底接源极。第一列是栅压（V），其余是漏极电流（A），"
          "列名写着长（um）和漏压（V）", {"Vg": vg, **cols})
    cols = {f"Vsb{s:g}": gate(10.0, 0.05, vb=-s)["id"] for s in (0, 0.3, 0.6, 0.9, 1.2)}
    write("ihp_body.csv", "10 x 10 um 的 N 管，漏压 0.05 V，27 摄氏度。源极比衬底高 0 - 1.2 V 时的漏极电流（A）",
          {"Vg": vg, **cols})
    cols = {"Vg": vg}
    for t, k in TEMPS.items():
        cols[f"N {t}"] = gate(0.13, 1.2, t)["id"]
        c = pick(f"SG13_pmos~W10u0_L0u13_S548_2~dc_idvg~{k}", vb=0, vd=-1.2)
        have = {round(-v, 3): -i for v, i in zip(c["vg"], c["id"])}
        cols[f"P {t}"] = [have[round(v, 3)] for v in vg]
    write("ihp_temp.csv", "宽 10、长 0.13 um 的 N 管和 P 管，漏压 1.2 V，四个温度（摄氏度）。"
          "P 管的电压、电流都取绝对值。电流 A", cols)
    cols = {f"Vd{vd:g}": gate(10.0, vd, 125)["id"] for vd in (0.05, 1.2)}
    write("unknown.csv", "练习 thermo 用：10 x 10 um 的 N 管，温度先不告诉你。电压 V，电流 A", {"Vg": vg, **cols})
    return 0


if __name__ == "__main__":
    sys.exit(main())
