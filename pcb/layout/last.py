#!/usr/bin/env python3
"""寄出去以前的最后一遍：这一套文件互相对不对得上？只读文件，不需要 KiCad。

    last.py count4             六样东西互相对，再把零件表写到 build/count4-bom.csv
    last.py --bugs             把 count4 的文件改坏七次，每次只坏一处，看哪一条查得出来

文件本身画得对不对，是另外两件事：规则检查看 rules.py，文件和网表对不对看 pcb/basics 的 make etest。
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

from parts import HERE, Desk, wide
from lib import netlist
from lib.sexp import kid, kids, loads, val


class Box:
    """要寄出去的那一盒文件，和它们应当说的话。"""

    def __init__(self, desk: Desk, folder: Path):
        self.desk, self.dir = desk, folder
        self.text = {f.name: f.read_text(encoding="utf-8") for f in sorted(folder.iterdir())}
        self.name = desk.b.NAME
        net = desk.b.OUT / f"{self.name}.net"
        self.parts, _ = netlist.read(net)              # 原理图说有哪些器件；螺丝孔、测试点只是板上的铜，不用买，不用贴
        for c in kids(kid(loads(net.read_text(encoding="utf-8")), "components"), "comp"):
            if any(val(p, "name") == "exclude_from_bom" for p in kids(c, "property")):
                self.parts.pop(val(c, "ref"))

    def rows(self) -> list[dict]:
        """贴片坐标表。"""
        return list(csv.DictReader(io.StringIO(self.text[f"{self.name}-pos.csv"])))

    def bom(self) -> list[dict]:
        """零件表：值和封装都一样的归成一行。"""
        lines: dict = {}
        for ref, c in self.parts.items():
            lines.setdefault((c.value, c.footprint.split(":")[-1]), []).append(ref)
        return [{"数量": len(refs), "值": v, "封装": p,
                 "位号": " ".join(sorted(refs, key=lambda r: (r.rstrip("0123456789"), int(re.sub(r"\D", "", r)))))}
                for (v, p), refs in sorted(lines.items(), key=lambda q: q[1][0])]


# ---- 六样 ------------------------------------------------------------------------------------
def same_day(x: Box) -> list[str]:
    """都是同一次导出的。每个文件里都写着日期。"""
    dates = {}
    for name, text in x.text.items():
        m = re.search(r'CreationDate"?[,:] ?"?([0-9T:-]+)', text)
        if m:
            dates.setdefault(m.group(1), []).append(name)
    if len(dates) == 1:
        return []
    rare = min(dates, key=lambda d: len(dates[d]))
    return [f"{'、'.join(dates[rare])} 的日期是 {rare[:10]}，和别的不一样"]


def all_layers(x: Box) -> list[str]:
    """清单（.gbrjob）里写的每一层都有文件，文件自己也说是那一层；钻孔文件也在。"""
    job = json.loads(x.text[f"{x.name}-job.gbrjob"])
    bad = []
    for f in job["FilesAttributes"]:
        text, want = x.text.get(f["Path"]), f["FileFunction"].lower().replace("solderpaste", "paste")
        if text is None:
            bad.append(f"清单里有 {f['Path']}（{f['FileFunction']}），盒子里没有")
        elif want not in re.search(r"TF\.FileFunction,([^*]+)", text)[1].lower():        # 两边的大小写不一样
            bad.append(f"{f['Path']} 不是 {f['FileFunction']}")
    copper = sum(f["FileFunction"].startswith("Copper") for f in job["FilesAttributes"])
    if copper != x.desk.b.LAYERS:
        bad.append(f"设计是 {x.desk.b.LAYERS} 层，清单里只有 {copper} 层铜")
    return bad + [f"没有 {x.name}-{k}.drl" for k in ("PTH", "NPTH") if f"{x.name}-{k}.drl" not in x.text]


def poured(x: Box) -> list[str]:
    """板上画了哪几片铜，文件里就有哪几片。没有重新铺铜就导出，kicad-cli 照样说成功，文件里却只有线和焊盘。"""
    pcb = loads((x.desk.b.OUT / f"{x.name}.kicad_pcb").read_text(encoding="utf-8"))
    bad = []
    for z in kids(pcb, "zone"):
        net, layer = val(z, "net"), val(z, "layer")
        f = next((n for n in x.text if n.startswith(f"{x.name}-{layer.replace('.', '_')}.")), "")
        if f and net not in filled(x.text[f]):
            bad.append(f"{f} 里没有 {net} 那片铜")
    return bad


def filled(text: str) -> set[str]:
    """Gerber 里 G36 到 G37 之间是一片实心的铜，前面的 TO.N 写着它是哪个网络。"""
    net, out = "", set()
    for line in text.splitlines():
        if line.startswith("%TO.N,"):
            net = line[6:-2]
        elif line == "G36*":
            out.add(net)
    return out


def outline(x: Box) -> list[str]:
    """外形线围出来的大小。"""
    text = next((t for t in x.text.values() if "TF.FileFunction,Profile" in t), "")
    at = [(int(a) / 1e6, int(b) / 1e6) for a, b in re.findall(r"^X(-?\d+)Y(-?\d+)", text, re.M)]
    w, h = (max(q) - min(q) for q in zip(*at))
    want = x.desk.board["size"]
    return [] if math.dist((w, h), want) < 0.01 else [f"外形是 {w:g} x {h:g} mm，设计是 {want[0]:g} x {want[1]:g}"]


def holes(x: Box) -> list[str]:
    """每种孔径的孔数，和布线结果、插件的孔一样多。"""
    res = json.loads((x.desk.b.OUT / "routes.json").read_text(encoding="utf-8"))
    want = Counter(round(v["drill"], 3) for v in res["vias"])
    want += Counter(round(q["drill"], 3) for q in x.desk.board["holes"] if q["plated"])
    text = x.text.get(f"{x.name}-PTH.drl", "")
    size = {t: float(d) for t, d in re.findall(r"^(T\d+)C([\d.]+)$", text, re.M)}
    got, tool = Counter(), None
    for line in text.splitlines():
        if line in size:
            tool = size[line]
        elif re.match(r"X[-\d.]+Y", line):
            at = [float(v) for v in re.findall(r"[XY](-?[\d.]+)", line)]
            slot = math.dist(at[:2], at[2:]) if "G85" in line else 0        # 长孔：钻头从一头铣到另一头
            got[round(tool + slot, 3)] += 1
    return [f"{d:g} mm 的孔，钻孔文件里 {got[d]} 个，板上 {want[d]} 个" for d in sorted(want | got) if got[d] != want[d]]


def placed(x: Box) -> list[str]:
    """坐标表和零件表说的是同一批器件，位置和设计里一样。"""
    rows = {q["Ref"]: q for q in x.rows()}
    bad = [f"零件表里有 {r}，坐标表里没有" for r in x.parts if r not in rows]
    bad += [f"坐标表里有 {r}，零件表里没有" for r in rows if r not in x.parts]
    h = x.desk.board["size"][1]
    for ref, q in rows.items():
        if ref in x.parts and q["Val"] != x.parts[ref].value:
            bad.append(f"{ref}：坐标表说是 {q['Val']}，原理图说是 {x.parts[ref].value}")
        if ref in x.desk.hand:
            u, v, a = x.desk.hand[ref]
            off = math.dist((float(q["PosX"]), float(q["PosY"])), (u, h - v))
            if off > 0.01:
                bad.append(f"{ref} 离设计的位置 {off:.1f} mm")
            elif (float(q["Rot"]) - a) % 360 > 0.1:
                bad.append(f"{ref} 的角度是 {q['Rot']}，设计里是 {a:g}")
    return bad


CHECKS = [("同一次导出", same_day), ("一层不少", all_layers), ("铺铜", poured), ("外形", outline), ("孔的个数", holes),
          ("器件", placed)]


# ---- 改坏 ------------------------------------------------------------------------------------
def old_drill(d, n):
    f = d / f"{n}-PTH.drl"                             # 上一版的钻孔文件：少两个孔，忘了换
    rows = f.read_text(encoding="utf-8").split("\n")
    first = next(i for i, t in enumerate(rows) if t.startswith("X"))
    f.write_text("\n".join(rows[:first] + rows[first + 2:]), encoding="utf-8")


def inches(d, n):
    f = d / f"{n}-pos.csv"                             # 坐标表导出成了英寸
    f.write_text(re.sub(r"(\d+\.\d{6}),(\d+\.\d{6})", lambda m: f"{float(m[1]) / 25.4:.6f},{float(m[2]) / 25.4:.6f}",
                        f.read_text(encoding="utf-8")), encoding="utf-8")


def lost_mask(d, n):
    (d / f"{n}-B_Mask.gbs").unlink()                   # 打包的时候漏了一个


def not_poured(d, n):
    for f in d.glob(f"{n}-*_Cu.*"):                    # 工程里没有存铺好的铜，没有重新铺就导出
        f.write_text(re.sub(r"^G36\*\n.*?^G37\*\n", "", f.read_text(encoding="utf-8"), flags=re.M | re.S),
                     encoding="utf-8")


def not_fitted(d, n):
    f = d / f"{n}-pos.csv"                             # C4 在坐标表里不见了
    f.write_text("".join(t for t in f.read_text(encoding="utf-8").splitlines(True) if not t.startswith('"C4"')),
                 encoding="utf-8")


def new_value(d, n):
    f = d / f"{n}-pos.csv"                             # 原理图改过 R4，坐标表还是旧的
    f.write_text(f.read_text(encoding="utf-8").replace('"R4","330"', '"R4","1k"'), encoding="utf-8")


def two_days(d, n):
    f = d / f"{n}-F_Cu.gtl"                            # 正面的铜是昨天的
    f.write_text(f.read_text(encoding="utf-8").replace("2026-12-26", "2026-12-25"), encoding="utf-8")


BUGS = [("钻孔文件是旧的", old_drill), ("坐标导成了英寸", inches), ("漏了反面的阻焊", lost_mask),
        ("没有铺铜就导出", not_poured), ("坐标表少一个电容", not_fitted), ("改了阻值没有重新导出", new_value),
        ("正面的铜是昨天的", two_days)]


def look(x: Box) -> list[tuple[str, list[str]]]:
    return [(name, check(x)) for name, check in CHECKS]


def bugs() -> int:
    desk = Desk("count4")
    missed = 0
    for name, spoil in BUGS:
        d = HERE / "build" / "fab_bad"
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(desk.b.OUT / "fab", d)
        spoil(d, "count4")
        hits = [(k, bad) for k, bad in look(Box(desk, d)) if bad]
        missed += not hits
        print(f"  {wide(name, 24)}" + ("；".join(f"{k}：{bad[0]}" for k, bad in hits) or "没有查出来"))
    print(f"{'FAIL' if missed else 'PASS'}  七处毛病查出 {len(BUGS) - missed} 处")
    return 1 if missed else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board", nargs="?", default="count4")
    ap.add_argument("--bugs", action="store_true")
    a = ap.parse_args()
    if a.bugs:
        return bugs()
    desk = Desk(a.board)
    x = Box(desk, desk.b.OUT / "fab")
    ok = True
    for name, bad in look(x):
        ok &= not bad
        print(f"  {wide(name, 12)}{'；'.join(bad[:3]) or '对得上'}")
    rows = x.bom()
    f = HERE / "build" / f"{a.board}-bom.csv"
    f.parent.mkdir(exist_ok=True)
    with open(f, "w", encoding="utf-8", newline="") as out:
        w = csv.DictWriter(out, rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"  零件表：{sum(q['数量'] for q in rows)} 个器件，{len(rows)} 种")
    for q in rows if len(rows) < 12 else []:
        print(f"  {q['数量']:4d} 个  {wide(q['值'], 12)}{wide(q['封装'], 34)}{q['位号']}")
    print(f"{'PASS' if ok else 'FAIL'}  {a.board}：文件之间{'对得上' if ok else '对不上'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
