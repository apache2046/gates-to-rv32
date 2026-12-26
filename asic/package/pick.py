#!/usr/bin/env python3
"""给一颗裸片挑封装。表里是两家公司的数据：TI 把同一颗 20 脚的裸片放进五种封装，ST 把同一颗单片机放进七种。

    python3 -B pick.py                                             整张表
    python3 -B pick.py pins=48 area=60 h=1.0 theta=40              写下愿望，看谁做得到，做不到的差在哪里
    python3 -B pick.py pins=48 see=1 line=0.10

愿望：pins 至少几只脚；area 在板上最多占多少 mm²（连脚一起）；h 最多多高，mm；theta θJA 最大多少 K/W；nh 每只脚的电感最多多少 nH；
see=1 焊点要能用眼睛看见；line 板厂能做的最细的线，mm。line 决定球栅阵列里有几个球能从表层引出来，引不出来的要在焊盘上打激光孔，板子贵得多。
"""
from __future__ import annotations

import json
import sys

import shapes

SEEN = {"SOP": "看得见", "QFP": "看得见", "QFN": "只有侧面一点点", "BGA": "看不见", "WLCSP": "看不见"}
NAMES = {"pins": "脚", "area": "面积 mm²", "h": "高 mm", "theta": "θJA", "nh": "电感 nH", "see": "焊点", "line": "引出来的脚"}


def escape(r: dict, line: float) -> int:
    """表层能引出来几个球。最外一圈总能；相邻两个焊盘中间塞得下一根线（两边各留一份间距），第二圈也能。"""
    if r["land"] is None:
        return r["pins"]
    n = round(r["pins"] ** 0.5)
    return 4 * (n - 1) + (4 * (n - 3) if r["pitch"] - r["land"] >= 3 * line - 1e-9 else 0)


def table() -> list[dict]:
    out = []
    for r in shapes.data("packages.csv"):
        d = {k: float(v) if v else None for k, v in r.items() if k not in ("die", "name", "family", "pins")}
        out.append(dict(die=r["die"], name=r["name"], family=r["family"], pins=int(r["pins"]), area=d["l"] * d["w"], see=SEEN[r["family"]], **d))
    return out


def judge(r: dict, wish: dict) -> dict[str, str]:
    """每个愿望：'ok'，'没有数据'，或者差多少。"""
    out = {}
    for k, v in wish.items():
        if k == "see":
            out[k] = "ok" if not v or r["see"] == "看得见" else r["see"]
        elif k == "line":                                       # 四周出脚的封装，每只脚都在边上，总能引出来
            n, want = escape(r, v), int(wish.get("pins", r["pins"]))
            out[k] = "ok" if r["land"] is None or n >= want else f"只有 {n} 只"
        elif r[k] is None:
            out[k] = "没有数据"
        else:
            out[k] = "ok" if (r[k] >= v if k == "pins" else r[k] <= v) else f"{r[k]:g}" if k == "pins" else f"{r[k]:.3g}"
    return out


def main(argv: list[str]) -> int:
    wish = {k: float(v) for k, v in (a.split("=") for a in argv if "=" in a)}
    if set(wish) - set(NAMES):
        sys.exit(f"不认识的愿望：{'、'.join(set(wish) - set(NAMES))}\n{__doc__}")
    rows = table()
    if "--json" in argv:
        print(json.dumps([dict(r, verdict=judge(r, wish)) for r in rows], ensure_ascii=False))
        return 0
    if not wish:
        print("脚　长 × 宽（连脚）mm　高 mm　　脚距　θJA K/W　每只脚 nH　焊点")
        for r in rows:
            print(f"{r['pins']:2d}　{r['l']:5.2f} × {r['w']:5.2f}　　　　{r['h']:4.2f}　　{r['pitch']:.2f}　{r['theta']:7.1f}　　　{(format(r['nh'], '.1f') if r['nh'] else '　—')}　　　{r['see']}　{r['die']} {r['name']}")
        return 0
    good = []
    for r in rows:
        v = judge(r, wish)
        miss = [f"{NAMES[k]} {t}" for k, t in v.items() if t != "ok"]
        good += [r["name"]] if not miss else []
        print(f"{'可以' if not miss else '不行'}  {r['name']:<10}{'　'.join(miss)}")
    print("做得到的：" + ("、".join(good) or "一个也没有，得放掉一个愿望"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
