"""采购清单（BOM）和下单说明。

网表说板上有什么，parts.csv 说每一种去买哪一个型号。两边对上，写成一张清单：一种一行，后面跟着用在哪几个位号。
网表里有、parts.csv 里没有，或者反过来，都是错：前一种会漏买，后一种是图改了、表忘了改。
"""
from __future__ import annotations

import csv
import re
from fnmatch import fnmatchcase
from pathlib import Path

from . import netlist, stack

NOT_BOUGHT = ("TP", "H")                               # 测试点、螺丝孔：印在板上的，不用买


def table(f: Path) -> list[dict]:
    lines = [t for t in f.read_text(encoding="utf-8").splitlines() if t and not t.startswith("#")]
    return list(csv.DictReader(lines))


def _order(ref: str):
    m = re.match(r"([A-Z]+)(\d+)", ref)
    return m[1], int(m[2])


def collect(parts: Path, net: Path) -> list[dict]:
    """[{值, 封装, 型号, …, 位号: [...], 只数}]，按 parts.csv 的次序。对不上就报错。"""
    comps, _ = netlist.read(net)
    rows = [dict(r, 位号=[], 找=r["封装"]) for r in table(parts)]
    lost = []
    for ref in sorted(comps, key=_order):
        if _order(ref)[0] in NOT_BOUGHT:
            continue
        c, name = comps[ref], comps[ref].footprint.split(":")[-1]
        hit = [r for r in rows if fnmatchcase(c.value, r["值"]) and fnmatchcase(name, r["找"])]
        if len(hit) == 1:
            hit[0]["位号"].append(ref)
            hit[0]["封装"] = name                      # 从此写全名，不写通配符
        else:
            lost.append(f"{ref}（{c.value}，{name}）在 {parts.name} 里有 {len(hit)} 行")
    lost += [f"{r['值']}（{r['封装']}）在 {parts.name} 里，板上没有" for r in rows if not r["位号"]]
    if lost:
        raise SystemExit("采购清单对不上：\n  " + "\n  ".join(lost))
    same: dict[str, dict] = {}                         # 型号一样的并成一行：三个 2 x 4 插针
    for r in rows:
        one = same.setdefault(r["编号"], r)
        if one is not r:
            one["位号"] = sorted(one["位号"] + r["位号"], key=_order)
            one["值"] += " " + r["值"]
    return [dict(r, 只数=len(r["位号"])) for r in same.values()]


def cost(rows: list[dict]) -> float:
    return round(sum(float(r["单价"]) * r["只数"] for r in rows), 2)


def write(rows: list[dict], out: Path) -> None:
    """表头用贴片厂认得的英文名字。"""
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "Manufacturer Part",
                    "Manufacturer",
                    "Quantity", "Unit USD", "Remark"])
        for r in rows:
            word = r["型号"] if r["值"] == "*" else r["值"]
            w.writerow([word, ",".join(r["位号"]), r["封装"], r["编号"], r["型号"], r["厂家"],
                        r["只数"], r["单价"], r["说明"]])


def order_note(b, routes: dict, holes: list) -> str:
    """下单时网页上要选的那些项，照这块板真正用到的填。"""
    thin = min(t["width"] for t in routes["tracks"])
    gap = min(c["clearance"] for c in b.CLASSES)
    drills = [v["drill"] for v in routes["vias"]] + [q["drill"] for q in holes if q["plated"]]
    lines = [f"{b.NAME}：给电路板工厂的下单说明（lib/bom.py 从板子本身算出来）", "",
             f"尺寸          {b.SIZE[0]:g} x {b.SIZE[1]:g} mm",
             f"层数          {b.LAYERS}",
             f"叠层          {b.STACK}，成品厚 {stack.thickness(b.STACK):.2f} mm",
             f"最细的线      {thin:g} mm，最小的间距 {gap:g} mm",
             f"最小的孔      {min(drills):g} mm，过孔外径 {min(v['size'] for v in routes['vias']):g} mm",
             "外层铜厚      1 盎司（35 µm）",
             "过孔          盖油（默认）",
             "表面处理      沉金：QFN 和 0.5 mm 间距的焊盘要平",
             "", "从上到下："]
    copper = iter(stack.names(b.LAYERS))
    use = {"F.Cu": "器件、信号", "In1.Cu": "地", "In2.Cu": "电源", "B.Cu": "信号"} if b.LAYERS == 4 else {}
    for kind, mm, *rest in stack.STACKS[b.STACK]:
        if kind == "copper":
            name = next(copper)
            lines.append(f"  铜        {mm:<7g} mm  {name:8} {use.get(name, '')}".rstrip())
        else:
            name = "半固化片" if kind == "prepreg" else "芯板    "
            lines.append(f"  {name}  {mm:<7g} mm  {rest[0]}，介电常数 {rest[1]:g}")
    return "\n".join(lines) + "\n"
