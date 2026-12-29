"""手册里的规则，工艺库的三份规则文件各写了哪些？按规则的编号去找。要装全套工艺库；没装就打印录下来的。

    python3 cover.py            每一族有几条，Magic 写了几条，给 KLayout 的两份（sky130A_mr.drc 和 sky130A.lydrc）各写了几条，都没有的是哪些
    python3 cover.py poly       这一族的每一条

只看写着数的规则；去掉铜工艺的（记号 CU）和手册说明了不由程序检查的（记号 NC）。编号出现在规则文件里，算写了；写得对不对，
要拿画错的版图去试（rules.py）。
"""
from __future__ import annotations

import csv
import re
import sys

from kit import DATA, FULL, pad, recorded, table

FAMILY = {"nwell": "N 阱", "difftap": "有源区", "poly": "多晶硅", "npc": "去氮化硅", "licon": "接触孔", "li": "局部互连", "ct": "mcon", "m1": "第 1 层金属", "via": "过孔", "m2": "第 2 层金属",
          "via2": "过孔 2", "m3": "第 3 层金属", "via3": "过孔 3", "m4": "第 4 层金属", "via4": "过孔 4", "m5": "第 5 层金属"}


def manual() -> list[dict]:
    rows = [r for r in csv.DictReader(open(DATA / "manual_rules.csv", encoding="utf-8")) if re.fullmatch(r"\d+(\.\d+)?", r["value"])]
    for r in rows:
        r["rule"] = re.sub(r"\.-$", "", r["rule"])                       # 局部互连那一族，手册里多写了一个 .-
    return [r for r in rows if r["rule"].split(".")[0] in FAMILY and not {"CU", "NC"} & set(r["flags"].split())]


def norm(s: str) -> str:
    """两份文件各有各的写法：diff/tap.2、met1.3b、mcon.1、791_m1.4、difftap.1_a；统一成手册的写法。"""
    s = re.sub(r"^\d+_", "", s.strip()).replace("diff/tap", "difftap").replace("LU", "lu")
    s = re.sub(r"^met(\d)", r"m\1", s)
    s = re.sub(r"^mcon\.", "ct.", s)
    return re.sub(r"_[a-z]$", "", s)


def named(rel: str) -> set[str]:
    """规则文件里出现过的编号。m1.3ab 是 m1.3a 和 m1.3b。整行的注释不算：里面常写着“这一条没有写”。"""
    out = set()
    text = re.sub(r"(?m)^\s*#.*$", "", (FULL / rel).read_text(encoding="utf-8", errors="replace"))
    for m in re.findall(r"[\w/]+\.\d+[a-z]*", text):
        n = norm(m)
        out.add(n)
        if t := re.fullmatch(r"(.*\d)([a-z]{2,})", n):
            out |= {t[1] + c for c in t[2]}
    return out


def main(argv: list[str]) -> int:
    if not FULL:
        recorded("cover", "没有装全套工艺库")
    mag, kl, old = named("libs.tech/magic/sky130A-drc.tech"), named("libs.tech/klayout/drc/sky130A_mr.drc"), named("libs.tech/klayout/drc/sky130A.lydrc")
    rows, none = [], []
    every = manual()
    for fam, zh in FAMILY.items():
        rules = [r for r in every if r["rule"].split(".")[0] == fam]
        a, b, c = [[r for r in rules if r["rule"] in s] for s in (mag, kl, old)]
        lost = [r for r in rules if r["rule"] not in mag | kl | old]
        two = [r for r in rules if r["rule"] not in mag | kl]
        rows.append([f"{fam}（{zh}）", *(str(len(x)) for x in (rules, a, b, c, two, lost)), " ".join(r["rule"] for r in lost)])
        none += lost
        if argv == [fam]:
            for r in rules:
                print(f"  {pad(r['rule'], 12)}{'M' if r in a else '-'}{'K' if r in b else '-'}{'L' if r in c else '-'}  {r['value']:>7} {r['unit']:<4}{r['text'][:90]}")
    if argv:
        return 0
    n = [sum(int(r[k]) for r in rows) for k in range(1, 7)]
    print(table(["哪一族", "手册", "Magic", "_mr.drc", ".lydrc", "前两份都没有", "三份都没有"], [*(r[:7] for r in rows), ["合计", *map(str, n)]]))
    print("三份都没有的：")
    for r in rows:
        if r[7]:
            print("  " + r[7])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
