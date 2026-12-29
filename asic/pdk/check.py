#!/usr/bin/env python3
"""这个目录的自我检查：读出来的数和纸笔算的比，认出来的器件和网表比，检查器和考题比；再把程序故意改坏，看检查发不发现。

    python3 -B check.py            全部
    python3 -B check.py quick      不跑 ngspice，也不跑改坏的程序
"""
from __future__ import annotations

import csv
import math
import os
import random
import re
import shutil
import subprocess
import sys

import draw
import measured
import mini
import readgds
import readtech
import recog
import silicon
import wire
from kit import B, DATA, HERE, REC, have, path
from plane import Plane

SAY = {"bad": 0}
BUGS = [   # 文件，把哪一句，改成什么，这算什么错
    ("plane.py", "n = cells(w)\n        fits", "n = cells(w) - 1\n        fits", "量宽度少算一格"),
    ("plane.py", "for x, lo, hi in edges if lo <= y < hi", "for x, lo, hi in edges if lo <= y <= hi", "多边形多扫一行"),
    ("recog.py", '"licon", ("sd", "tap", "poly"), "li1"', '"licon", ("sd", "tap"), "li1"', "接触孔连不到多晶硅"),
    ("recog.py", 'if has("hvtp") else', 'if has("hvtr") else', "高阈值的层认错"),
    ("readtech.py", "for line in (text or read(TLEF)).splitlines():", "for line in (text or read(TLEF)).splitlines()[:150]:", "LEF 只读了一半"),
    ("readtech.py", 'cur.setdefault("SPACING", [nums[1]])', 'cur.setdefault("SPACING", [nums[0]])', "间距表读错了一列"),
    ("wire.py", "w - sq / (2 * rcx(name)[1][0][3])", "w - sq / rcx(name)[1][0][3]", "表里的电阻忘了乘 2"),
    ("readgds.py", '- 64)', '- 65)', "GDS 的浮点数，指数差 1"),
    ("mini.py", "if one.area() < v - 1e-9:", "if one.area() < v / 2:", "面积规则松了一半"),
    ("silicon.py", "sum(d * d for d in diffs) / 2 / len(diffs)", "sum(d * d for d in diffs) / len(diffs)", "两个管子的差，忘了方差要除以 2"),
    ("silicon.py", "a, x = n / 2, n * (got / true) ** 2 / 2", "a, x = n / 2, n * (got / true) ** 2", "χ² 分布少除一个 2"),
]


def say(ok, name: str, text: str = "") -> None:
    SAY["bad"] += not ok
    print(f"{'ok  ' if ok else 'FAIL'}  {name}{'：' if text else ''}{text}", flush=True)


def near(a: float, b: float, tol: float = 0.005) -> bool:
    return abs(a - b) <= tol * abs(b)


def files() -> None:
    lib = readgds.cells(path(readgds_cells()))
    say(readgds.real8(bytes([0x3E, 0x41, 0x89, 0x37, 0x4B, 0xC6, 0xA7, 0xF0])) == 0.001, "GDS 的八字节浮点数", "3e 41 89 37 4b c6 a7 f0 是 0.001")
    box = [p for *_, q in lib["sky130_fd_sc_hd__inv_1"]["polys"] for p in q]
    size = readtech.lef_cell("inv_1")["size"]
    edge = next(q for a, b, q in lib["sky130_fd_sc_hd__inv_1"]["polys"] if (a, b) == (236, 0))
    say(near(max(x for x, _ in edge), size[0]) and near(max(y for _, y in edge), size[1]) and bool(box), "反相器的边界，GDS 和 LEF 说的一样", f"{size[0]} × {size[1]} µm")
    q = readtech.lef_layers()
    say(len([1 for v in q.values() if v.get("TYPE") == "ROUTING"]) == 6 and q["met5"]["WIDTH"] == [1.6], "技术 LEF 读出六层走线", "met5 最细 1.6 µm")
    gaps = [q[m]["SPACING"][0] for m in ["li1", *readtech.METALS]]
    say(gaps == [0.17, 0.14, 0.14, 0.3, 0.3, 1.6] and q["met1"]["WIDE"] == [3.0, 0.28], "间距写在表里，也读得出来", " ".join(map(str, gaps)))
    h = readtech.magic()["height"]
    steps = [("mcon", "li1"), ("met1", "mcon"), ("via", "met1"), ("met2", "via"), ("via2", "met2"), ("met3", "via2"), ("via3", "met3"), ("met4", "via3"), ("via4", "met4"), ("met5", "via4")]
    say(all(abs(h[a][0] - sum(h[b])) < 1e-3 for a, b in steps), "每一层的底面正好是下一层的顶面", f"met5 的顶面在 {sum(h['met5']):.2f} µm")
    rows = [r for r in csv.DictReader(open(DATA / "census.csv"))]
    say(sum(int(r["files"]) for r in rows) > 4000, "清点表", f"{sum(int(r['files']) for r in rows):,} 个文件")


def readgds_cells() -> str:
    from kit import CELL_GDS
    return CELL_GDS


def shapes() -> None:
    p = Plane.blank((0, 0, 2, 2))
    p.paint(0, 0, 1, 0.14)
    say(not p.thin(0.14) and bool(p.thin(0.145)), "0.14 宽的线：要 0.14 通过，要 0.145 报错")
    p.paint(0, 0.28, 1, 0.5)
    say(not p.gaps(0.14) and bool(p.gaps(0.145)), "隔 0.14 的两根线：要 0.14 通过，要 0.145 报错")
    say(near(p.area(), 0.14 + 0.22) and len(p.islands()) == 2, "面积和块数")
    want = {"good": set(), "contact": set(), "endcap": {"poly.8"}, "narrow": {"difftap.2"}, "npc": set(), "nwell": {"difftap.9"}, "short_gate": {"poly.1a"}, "two_sides": {"li.5", "li.6"},
            "wide": {"m1.3", "m1.6"}}
    got = {f.stem: {n for n, *_ in mini.check(draw.load(f)[0])} for f in sorted((HERE / "broken").glob("*.txt"))}
    say(got == want, "自己的检查器，九份小版图", "该报的都报，不该报的不报" if got == want else str(got))
    seen = 0
    for cell in ("inv_1", "nand2_1", "nor2_1", "a21oi_1", "mux2_1"):
        a, b = recog.netlist(*recog.layers(cell)), recog.reference(cell)
        seen += len(a) if recog.same(a, b, {"A", "B", "A0", "A1", "A2", "B1", "S", "X", "Y", "VPWR", "VGND"}) else -99
    say(seen == 28, "从图形认晶体管，五个单元和网表一样", f"{seen} 个晶体管")
    a = recog.reference("nand2_1")
    b = [(k, w, n, s, {"A": "B", "B": "A"}.get(g, g) if k[0] == "n" else g, d) for k, w, n, s, g, d in a]
    say(not recog.same(a, b, {"A", "B", "Y", "VPWR", "VGND"}), "把与非门的两个 N 管对调，比对看得出来")


def wires() -> None:
    say(near(wire.ohms("met1", 100, real=False), 0.125 * 100 / 0.14) and near(wire.ohms("met1", 100), 123.76, 0.001), "100 µm 的 met1，两种算法", "89.29 和 123.76 Ω")
    q, h = readtech.lef_layers(), readtech.magic()["height"]
    eps = [q[m]["CAPACITANCE"][0] * 1e6 * h[m][0] / wire.EPS0 for m in readtech.METALS]
    say(all(3.7 < e < 4.1 for e in eps), "从电容反推的介电常数都在二氧化硅附近", " ".join(f"{e:.2f}" for e in eps))
    t, r, c = 0.0, wire.ohms("met3", 1000) / 2000, wire.farads("met3", 1000) / 2000      # 拆成两千小段，一段一段加
    for k in range(2000):
        t += r * c * (2000 - k - 0.5)
    say(near(0.5 * wire.ohms("met3", 1000) * wire.farads("met3", 1000), t), "一根线自己的延迟是 RC 的一半", f"1 mm 的 met3，{t / 1000:.2f} ps")
    m = {(x["layer"], x["w"]): x["ohm"] for x in measured.lines()}
    say(near(m["met1", 0.18], 591.67, 0.001) and near(m["met2", 2.6], 22.66, 0.002), "硅片上四根线的电阻", "591.7、21.1、595.4、22.7 Ω")
    text = (REC / "wires.txt").read_text(encoding="utf-8")
    row = re.search(r"^  met1 .*", text, re.M)[0].split()
    say(near(float(row[2]), wire.ohms("met1", 100, real=False), 0.001) and near(float(row[5]), wire.ohms("met1", 100), 0.001), "录下来的提取结果和手算对得上")


def pairs() -> None:
    """自己造样本：真正的 σ 是 27，八对一组，量三万组。算出来的 σ 和“这么小的可能”要对得上。"""
    rnd, many = random.Random(1), 30000
    got = [silicon.sigma([rnd.gauss(0, 27) - rnd.gauss(0, 27) for _ in range(8)]) for _ in range(many)]
    say(near(math.sqrt(sum(s * s for s in got) / many), 27, 0.01), "八对管子合成一个 σ", f"造三万组，平均 {math.sqrt(sum(s * s for s in got) / many):.2f}，该是 27")
    share = sum(s <= 15.1 for s in got) / many
    say(abs(share - silicon.smaller(15.1, 27, 8)) < 0.006, "量出来不超过 15.1 的可能", f"数出来 {100 * share:.1f}%，公式 {100 * silicon.smaller(15.1, 27, 8):.1f}%")
    say(near(silicon.smaller(1, 1, 2), 1 - math.exp(-1), 1e-9), "两个自由度的 χ²", "1 − 1/e")
    small = [p for p in silicon.pairs() if p[1:3] == (0.42, 0.15)]
    say(len(small) == 8, "最小的尺寸有八对")


def devices() -> None:
    if not have("ngspice"):
        print("跳过  器件的模型没有装：python3 tools/setup.py --spice")
        return
    import zoo
    cs, old = zoo.curves(), {r["device"]: r for r in csv.DictReader(open(DATA / "fets.csv"))}
    ref = zoo.etest()
    off = [f"{n} {vt:.3f}" for n, w, length, volt, _ in zoo.FETS for vt, ion, _ in [zoo.numbers(cs[n], volt)] if not (abs(vt - float(old[n]["vt"])) < 0.003 and near(ion / w * 1e6, float(old[n]["ion_uA_per_um"]), 0.01))]
    say(not off, "九种晶体管，和 data/fets.csv 里存的一样", "、".join(off))
    far = [n for n, w, length, volt, _ in zoo.FETS if (r := ref.get((n, float(w), length))) and abs(zoo.numbers(cs[n], volt)[0] - float(r["vt"])) > 0.055]
    say(not far or far == ["nfet_03v3_nvt"], "阈值和手册的测试表差不到 0.055 V，只有 3.3 V 的原生管例外", "、".join(far))
    import temper
    tc, got = temper.written(), temper.ohms([temper.POLY, temper.WELL + "26.5"], "tt", (25, 125))
    r = [got[1][k] / got[0][k] for k in (0, 1)]
    say(near(r[0], temper.factor(tc["poly"], 125), 0.002) and near(r[1], temper.factor(tc["well"], 125), 0.002), "补过的两种电阻，125 °C 时和照文件笔算的一样", f"{r[0]:.3f} 倍和 {r[1]:.3f} 倍")
    old = temper.ohms([temper.POLY, temper.WELL + "26.5"], "kit", (25, 125))
    if near(old[1][0] / old[0][0], r[0], 0.01) and near(old[1][1] / old[0][1], r[1], 0.01):
        print("注意  厂家的文件原样仿真也对了：ngspice 换了版本，书上那一节要改")


def sabotage() -> None:
    """抄一份，改坏一处，重跑上面的检查：应当有一条不过。"""
    d = B / "sabotage"
    for k, (name, a, b, zh) in enumerate(BUGS):
        shutil.rmtree(d, ignore_errors=True)
        here = d / "asic" / "pdk"
        shutil.copytree(HERE, here, ignore=shutil.ignore_patterns("build", "__pycache__"))
        (here / "build").mkdir()
        t = (here / name).read_text(encoding="utf-8")
        if t.count(a) != 1:
            say(False, f"改坏 {name}：{zh}", "要改的那一句找不到")
            continue
        def again():
            return subprocess.run([sys.executable, "-B", "check.py", "quick"], cwd=here, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=os.environ | {"PYTHONDONTWRITEBYTECODE": "1"})
        if k == 0:
            say(again().returncode == 0, "对照：抄出来、不改，全部通过")
        (here / name).write_text(t.replace(a, b), encoding="utf-8")
        p = again()
        out = p.stdout.decode("utf-8", "replace")
        why = next((x[6:60] for x in out.splitlines() if x.startswith("FAIL  ") and "：" in x), out.strip().splitlines()[-1][:60] if out.strip() else "")
        say(p.returncode != 0, f"改坏 {name}（{zh}），检查发现了", why)
    shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    quick = "quick" in sys.argv
    files()
    shapes()
    wires()
    pairs()
    if not quick:
        devices()
        sabotage()
        r = subprocess.run([sys.executable, "-B", "record.py", "check"], cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        say(r.returncode == 0, "rec/ 里录下来的结果和现在的脚本是一对", r.stdout.decode("utf-8", "replace").strip().splitlines()[-1])
    print("FAIL" if SAY["bad"] else "PASS", " asic/pdk 自检" + (f"，{SAY['bad']} 条不过" if SAY["bad"] else ""))
    sys.exit(bool(SAY["bad"]))
