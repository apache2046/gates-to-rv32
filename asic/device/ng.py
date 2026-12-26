#!/usr/bin/env python3
"""向 ngspice 要 SKY130 晶体管的曲线。没有装 ngspice，或者没有下载晶体管模型，
就用 data/sky130.csv 里存好的同样几条。

    from ng import V, WIDTH, curves
    a, b = curves(["nfet_01v8 L=20 Vd=0.05", "pfet_01v8_hvt L=0.15 Vg=1.2 T=125"])
一条曲线写成一句话：型号，长（微米），固定的那个电压；没有写的那个从 0 扫到 1.8 V，
每 0.02 V 一点，就是 V 这一列。还可以加 Vsb=源极比衬底高多少、T=摄氏温度。
P 管的电压和电流都取绝对值。宽和标准单元 inv_1 里的两只管子一样，旁边 0.2 微米就是隔离槽。

    python3 ng.py --save     重新跑一遍全部曲线，存进 data/sky130.csv（作者用）
    python3 ng.py --test     抽几条重新跑，和存好的比
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

from show import columns

HERE = Path(__file__).resolve().parent
MODEL = HERE.parents[1] / ".tools" / "pdk" / "sky130_spice" / "models_tt.spice"
WIDTH = {"nfet_01v8": 0.65, "pfet_01v8_hvt": 1.0}
V = [k / 50 for k in range(91)]
BREW = ("/opt/homebrew/bin/ngspice", "/usr/local/bin/ngspice")


def ngspice() -> str | None:
    """PATH 里没有的话，再看看 Homebrew 的两个老地方。"""
    return shutil.which("ngspice") or next((p for p in BREW if Path(p).exists()), None)


def live() -> bool:
    return bool(ngspice()) and MODEL.exists()


def parse(ask: str) -> dict:
    """“nfet_01v8 L=20 Vd=0.05” → {kind: nfet_01v8, L: 20, Vd: 0.05, Vsb: 0, T: 25}"""
    kind, *rest = ask.split()
    p = {"kind": kind, "Vsb": 0.0, "T": 25.0}
    p.update((k, float(v)) for k, v in (t.split("=") for t in rest))
    return p


def deck(group: list[dict], moving: str, name: str) -> str:
    """一份网表：所有管子共用一个从 0 扫到 1.8 V 的电压源 Vs，接栅极（moving = g）或漏极（d）。"""
    out = [f"* {len(group)} transistors, sweep V{moving}", f'.include "{MODEL}"',
           f".temp {group[0]['T']:g}", ".option gmin=1e-18", "Vs s 0 0"]
    for k, p in enumerate(group):
        sign = -1 if p["kind"].startswith("p") else 1       # P 管的一切反过来：把电压翻个面
        held = sign * p["Vd" if moving == "g" else "Vg"]
        drain, gate = (f"f{k}", f"m{k}") if moving == "g" else (f"m{k}", f"f{k}")
        out += [f"E{k} m{k} 0 s 0 {sign}", f"Vf{k} f{k} 0 {held:g}",
                f"Vb{k} b{k} 0 {-sign * p['Vsb']:g}",
                f"X{k} {drain} {gate} 0 b{k} sky130_fd_pr__{p['kind']}"
                f" w={WIDTH[p['kind']]:g} l={p['L']:g} sa=0.2 sb=0.2"]
    source, many = "Vf" if moving == "g" else "E", range(len(group))      # 量接漏极的那个电压源
    out += [".control", "dc Vs 0 1.8 0.02", *(f"let c{k} = abs(i({source}{k}))" for k in many)]
    out += ["set wr_singlescale", f"wrdata {name}.txt " + " ".join(f"c{k}" for k in many)]
    return "\n".join([*out, ".endc", ".end", ""])


def run(work: Path, name: str, text: str) -> list[list[float]]:
    """跑一份网表，返回它写出的表格。"""
    (work / f"{name}.sp").write_text(text)
    table = work / f"{name}.txt"
    table.unlink(missing_ok=True)
    r = subprocess.run([ngspice(), "-b", f"{name}.sp"], cwd=work, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=600)
    log = r.stdout.decode("utf-8", "replace")
    if not table.exists() or re.search(r"^Error|could not find|singular", log, re.M):
        sys.exit(f"ngspice 出错（build/ng/{name}.sp）：\n" + "\n".join(log.splitlines()[-12:]))
    return [[float(x) for x in t.split()] for t in table.read_text().splitlines() if t.strip()]


def simulate(asks: list[str]) -> dict[str, list[float]]:
    """温度相同、扫的电压也相同的，放进同一份网表一起跑。"""
    work, out, todo = HERE / "build" / "ng", {}, {}
    work.mkdir(parents=True, exist_ok=True)
    (work / ".spiceinit").write_text("set ngbehavior=hsa\nset skywaterpdk\nset ng_nomodcheck\n")
    for a in dict.fromkeys(asks):
        p = parse(a)
        todo.setdefault(("g" if "Vd" in p else "d", p["T"]), []).append(a)
    for (moving, temp), group in todo.items():
        name = f"{moving}_{temp:g}"
        rows = run(work, name, deck([parse(a) for a in group], moving, name))
        out.update((a, [r[k + 1] for r in rows]) for k, a in enumerate(group))
    return out


def curves(asks: list[str]) -> list[list[float]]:
    """每句话对应一列电流（安），和 V 一一对应。"""
    if live():
        got = simulate(asks)
        return [got[a] for a in asks]
    got = columns("sky130.csv")
    for a in asks:
        if a not in got:
            sys.exit(f"存好的曲线里没有“{a}”。要自己换尺寸和电压，先装 ngspice 和模型："
                     "python3 tools/setup.py --spice")
    print("（没有找到 ngspice 或晶体管模型，用的是 data/sky130.csv 里存好的曲线）", file=sys.stderr)
    return [got[a] for a in asks]


def everything() -> list[str]:
    """这一章用到的全部曲线。"""
    import mosfet
    import short
    import temp
    return list(dict.fromkeys([*mosfet.ASKS, *short.ASKS, *temp.ASKS]))


def main() -> int:
    if not live():
        print("跳过：没有 ngspice 或晶体管模型，存好的曲线没有办法重新跑")
        return 0
    if "--save" in sys.argv:
        got = simulate(everything())
        rows = [["V", *got]] + [[f"{v:g}", *(f"{c[i]:.6g}" for c in got.values())]
                                for i, v in enumerate(V)]
        note = ["# SKY130 晶体管的电流（安），tt 工艺角；N 管宽 0.65 um，P 管宽 1 um。由 python3 ng.py --save"
                " 用 ngspice 算出，来源见 SOURCE.txt",
                "# 列名写着：型号 长（um） 固定的那个电压（V）；另一个电压是第一列"]
        text = "\n".join([*note, *(",".join(r) for r in rows)]) + "\n"
        (HERE / "data" / "sky130.csv").write_text(text, encoding="utf-8")
        print(f"存了 {len(got)} 条曲线，{len(text) / 1024:.0f} KB")
        return 0
    old, pick, worst = columns("sky130.csv"), everything()[::7], 0.0
    now = simulate(pick)
    for a in pick:
        worst = max([worst] + [abs(x - y) / (abs(y) + 1e-14) for x, y in zip(old[a], now[a])])
    print(f"{'PASS' if worst < 0.01 else 'FAIL'}  抽 {len(pick)} 条曲线重新跑，"
          f"和 data/sky130.csv 最多差 {worst:.2%}")
    return 0 if worst < 0.01 else 1


if __name__ == "__main__":
    sys.exit(main())
