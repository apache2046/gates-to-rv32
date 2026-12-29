"""让公共代码（../lib）像认识库里的单元一样认识自己画的单元。

    import own                          之后再 import cellnet、judge、pnr、signoff，用法不变：n.hand__rf4r2_1(…) 也能放
    own.route(case)                     pnr.run，面积里算上自己的单元
    own.sign(名字)                      signoff.check，带上自己的版图和晶体管网表
    own.verdict(名字, 结果)              一行话

做法：把 sky130 的 .lib 和自己的单元并成一份，LEF 放进一个合起来的目录，让公共代码从那里读。公共代码一行也没有改，只在这个进程里生效。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]                    # 一定放最前面，已经在后面也再放一次：asic/power 里也有一个 judge.py
OUT, MERGED = HERE / "out", HERE / "build" / "merged"

import cellnet as C  # noqa: E402


def merge(corner: str) -> Path:
    """库的 .lib 去掉最后一个大括号，接上自己的表格模板和单元。"""
    base, mine = Path(LIB0[corner]), OUT / f"hand_{corner}.lib"
    if not mine.exists():
        return base
    f = MERGED / f"{base.stem}__hand.lib"
    if not f.exists() or f.stat().st_mtime < max(base.stat().st_mtime, mine.stat().st_mtime):
        MERGED.mkdir(parents=True, exist_ok=True)
        a, b = base.read_text(encoding="utf-8").rstrip(), mine.read_text(encoding="utf-8").rstrip()
        tmpl = "\n".join(x for x in b.split("\n") if re.match(r"\s*(lu_table_template|power_lut_template)", x))
        tmp = f.with_suffix(".tmp")
        tmp.write_text(a[:a.rindex("}")] + tmpl + "\n" + b[b.index('    cell ("'):b.rindex("}")] + "}\n", encoding="utf-8")
        tmp.replace(f)
    return f


LIB0 = dict(C.LIB)
C.LIB.update({c: merge(c) for c in LIB0})
C._lib.clear()
C.INFO.clear(), C.SHORT.clear(), C.INS.clear(), C.OUTS.clear()
for _c in C.library()["cells"]:
    C.INFO[_c["name"]] = _c
    C.SHORT[_c["short"]] = _c
    C.INS[_c["short"]] = [p["name"] for p in _c["pins"] if p["direction"] == "input"]
    C.OUTS[_c["short"]] = [p["name"] for p in _c["pins"] if p["direction"] == "output"]
_full = C.pdks.full_of
C.pdks.full_of = lambda p, s: s if s.startswith("hand__") else _full(p, s)

import judge as J  # noqa: E402
import pnr  # noqa: E402


def _ref() -> Path:
    """库的目录，lef/ 里多一份自己的。别的都是指过去的链接。"""
    real, d = _ref0(), MERGED / "ref"
    if not (d / "lef").is_dir():
        (d / "lef").mkdir(parents=True, exist_ok=True)
        for x in ("techlef", "gds", "spice"):
            (d / x).symlink_to(real / x)
        for x in (real / "lef").glob("*.lef"):
            (d / "lef" / x.name).symlink_to(x)
        (d / "lef" / "zz_hand.lef").symlink_to(OUT / "hand.lef")
    return d


_ref0 = pnr.ref
pnr.ref = _ref


TAP = "sky130_fd_sc_hd__tapvpwrvgnd_1"
_script, _pin_xy = pnr.script, pnr.pin_xy


def _with_taps(case: dict, m: dict) -> list[str]:
    """case 里写了 taps（[(行, 格)]）时，井抽头照给定的位置放，不用工具的摆法：工具让相邻两行错开半格，会把整齐的列打歪。"""
    out = []
    for x in _script(case, m):
        if x.startswith("tapcell ") and "taps" in case:
            out.append(f"set tapm [[ord::get_db] findMaster {TAP}]")
            for k, (r, s) in enumerate(case["taps"]):
                out.append(f"set i [odb::dbInst_create [ord::get_db_block] $tapm tap_{k}]; $i setOrient {'MX' if r % 2 else 'R0'}; "
                           f"$i setLocation {round((pnr.EX + s * pnr.SITE) * 1000)} {round((pnr.EDGE + r * pnr.ROW) * 1000)}; $i setPlacementStatus FIRM")
            continue
        out.append(x)
    return out


pnr.script = _with_taps
pnr.pin_xy = lambda pins, w, h: {n: v for n, v in _pin_xy(pins, w, h).items() if not n.startswith("-")}      # 引脚名单里 "-1" 这样的是空位


def slots(n: int, wish: dict[str, float]) -> list[str]:
    """一条边上 n 个等距的位置，每个引脚放到离愿望最近的空位上。"""
    out = [f"-{k}" for k in range(n)]
    for name, x in sorted(wish.items(), key=lambda a: a[1]):
        k = min((k for k in range(n) if out[k].startswith("-")), key=lambda k: abs(k + 0.5 - x))
        out[k] = name
    return out


def route(case: dict) -> dict:
    r = pnr.run(case)
    if "error" in r:
        return r
    names = [c for c in re.findall(r"^\s*(\w+) (?:\\\S+|\w+) \(", (pnr.OUT / case["name"] / "out.v").read_text(encoding="utf-8"), re.M) if c in pnr.widths()]
    r |= {"cells": len(names), "cell_area": sum(pnr.widths()[c] for c in names) * pnr.SITE * pnr.ROW, "own": sum(c.startswith("hand__") for c in names)}
    r["util"] = r["cell_area"] / r["core"]
    (pnr.OUT / case["name"] / "result.json").write_text(json.dumps(r), encoding="utf-8")
    return r


def sign(name: str) -> dict:
    import signoff
    r = signoff.check(name, more_gds=[OUT / "hand.gds"], more_spice=[OUT / "hand.spice"])
    r["good"] = r["drc"] == 0 and r["lvs"]                                  # drc：Magic、KLayout 的两份规则文件、和 KLayout 另拼的一份比，三样加起来
    return r


def verdict(name: str, r: dict) -> str:
    same = f"{len(r['xor'])} 层不一样" if r["xor"] else "每层都一样"
    return (f"{'PASS' if r['good'] else 'FAIL'}  {name}：设计规则 Magic {r['magic']} 处、KLayout {len(r['klayout'])} 条，版图和网表{'一致' if r['lvs'] else '不一致'}（{r['devices']} 个器件）；"
            f"和 KLayout 另拼的一份比，{same}" + "".join("\n      " + w for w in r["why"]))
