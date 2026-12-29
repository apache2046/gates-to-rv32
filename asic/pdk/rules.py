"""broken/ 里的每一份小版图，自己写的 mini.py 和工艺库里的三份规则文件各查一遍。要装全套工艺库；没装就打印录下来的。

三份规则文件：Magic 的；流程用的 sky130A_mr.drc；KLayout 的 Tools → DRC 菜单里那一份 sky130A.lydrc，晶体管那几层默认不查，
所以查两遍：原样查一遍，把 FEOL 改成 true 再查一遍（改的是内存里的，文件不动）。

    python3 rules.py            全部
    python3 rules.py endcap     只查一份
"""
from __future__ import annotations

import sys

import draw
from kit import B, HERE, have, recorded, table
from mini import check


WHAT = {"good": "好的", "contact": "孔贴着栅极", "endcap": "栅极没出头", "narrow": "沟道太窄", "npc": "没画 npc", "nwell": "N 阱太近", "short_gate": "栅极太细", "two_sides": "li1 太小", "wide": "宽金属太挤"}


def short(found) -> str:
    """同一条规则的几个分支（licon.11 和 licon.11c）只写一个。"""
    names = dict.fromkeys(n for n, *_ in found)
    return " ".join(n for n in names if n[:-1] not in names) or "-"


def main(argv: list[str]) -> int:
    if not (have("magic") and have("klayout")):
        recorded("rules", "没有装 Magic 和 klayout 模块")
    from deck import by_klayout, by_magic
    B.mkdir(exist_ok=True)
    rows, lost, many = [], 0, {"flow": 0, "menu": 0, "menu-all": 0}
    for f in sorted((HERE / "broken").glob("*.txt"), key=lambda p: (p.stem != "good", p.stem)):
        if argv and f.stem not in argv:
            continue
        rects, names = draw.load(f)
        found = [check(rects), by_magic(rects, names)]
        for which in many:
            got, r = by_klayout(rects, names, which)
            lost += len(r["lost"])
            many[which] = r["rules"]
            found.append(got)
        rows.append([f.stem, WHAT.get(f.stem, ""), *map(short, found)])
    print(table(["文件", "画错了什么", "mini.py", "Magic", "_mr.drc", ".lydrc 原样", ".lydrc 全开"], rows, 7))
    print(f"没有报错的写 -。每份版图查几条：_mr.drc {many['flow']}，.lydrc 原样 {many['menu']}，全开 {many['menu-all']}；翻不了的句子 {lost} 句")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
