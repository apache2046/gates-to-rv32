#!/usr/bin/env python3
"""同一把尺子量两边：库里的单元也用这一章的程序重新量一遍。

    python3 yard.py foundry [角]     库里的几个单元：我们量的和代工厂 .lib 里写的差多少（延迟、转换时间、输入电容）
    python3 yard.py gates            窄一格的四种门，和库里的同名单元比：都由我们量
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "spice")]
import cells  # noqa: E402
import char  # noqa: E402
import spicelib as S  # noqa: E402
from pnr_sites import sites  # noqa: E402

FUNC = {"inv_1": (["A"], {"Y": "~A"}), "nand2_1": (["A", "B"], {"Y": "~(A&B)"}), "nor2_1": (["A", "B"], {"Y": "~(A|B)"}), "a21oi_1": (["A1", "A2", "B1"], {"Y": "~((A1&A2)|B1)"}),
        "fa_1": (["A", "B", "CIN"], {"COUT": "(A&B)|(CIN&(A|B))", "SUM": "A^B^CIN"})}
for _n, (_ins, _f, _, _) in cells.GATES.items():
    FUNC[_n] = (_ins.split(), {"Y": _f.replace("!", "~")})
SL, LO = [0.05, 0.16, 0.5], [2.0, 8.0, 25.0]


def foundry(corner: str) -> None:
    print(f"{corner}：转换时间 50、160、500 ps，负载 2、8、25 fF，每种组合我们量的 ÷ 代工厂的，平均（最小 – 最大）")
    tiny: list = []                                                            # 代工厂的数不到 20 ps 的格子，比值没有意义（边沿很缓时延迟可以接近 0），改看差几皮秒
    print(f"  {'单元':<10}{'上升延迟':>14}{'下降延迟':>14}{'上升转换':>14}{'下降转换':>14}   输入电容")
    for n in ("inv_1", "nand2_1", "nor2_1", "a21oi_1", "a22oi_1", "fa_1"):
        ins, f = FUNC[n]
        m = char.comb(n, f, ins, corner, SL, LO)
        got: dict = {}
        for a in m["arcs"]:
            for e in ("rise", "fall"):
                for what, key in (("delay", f"cell_{e}"), ("slew", f"{e}_transition")):
                    tab = table(n, a["out"], a["in"], a["sense"], key, corner)
                    for i, s in enumerate(SL):
                        for j, c in enumerate(LO):
                            theirs = 1000 * S.lookup(tab, s, c / 1000)
                            if theirs < 20:
                                tiny.append(abs(a[e][what][i][j] - theirs))
                            else:
                                got.setdefault((what, e), []).append(a[e][what][i][j] / theirs)
        cap = f"{sum(m['cap'][p] / (1000 * pin_cap(n, p, corner)) for p in ins) / len(ins):.2f}"
        show = lambda v: f"{sum(v) / len(v):.3f}（{min(v):.2f}–{max(v):.2f}）"
        print(f"  {n:<10}" + "".join(f"{show(got[k]):>17}" for k in (("delay", "rise"), ("delay", "fall"), ("slew", "rise"), ("slew", "fall"))) + f"   {cap}", flush=True)
    if tiny:
        print(f"  另有 {len(tiny)} 格代工厂的数不到 20 ps，不算比值；最多差 {max(tiny):.0f} ps")


def table(n: str, out: str, inp: str, sense: str, key: str, corner: str):
    """.lib 里的一张表。“和”这样的输出，同一只输入脚有两组：输入升、输出跟着升的，和反过来的。"""
    for g in S.groups(S.lib_cell(n, corner), "pin"):
        if g.startswith(f'pin ("{out}")'):
            for q in S.groups(g, "timing"):
                if S.attr(q, "related_pin") == inp and S.attr(q, "timing_sense") in (sense, "non_unate"):
                    return S.lut(S.groups(q, key)[0])
    raise KeyError((n, out, inp, sense))


def pin_cap(n: str, p: str, corner: str) -> float:
    for g in S.groups(S.lib_cell(n, corner), "pin"):
        if g.startswith(f'pin ("{p}")'):
            return float(S.attr(g, "capacitance"))
    raise KeyError(p)


def gates() -> None:
    print("转换时间 60 ps，负载 8 fF，tt；延迟取各只脚、各种状态里最慢的；能量是上升、下降合起来，减去负载的")
    print(f"  {'':<12}{'格':>3}{'上升 ps':>9}{'下降 ps':>8}{'平均输入电容 fF':>10}{'能量 fJ':>9}")
    for n, (ins, _, _, _) in cells.GATES.items():
        row = {}
        for who, name in (("库里的", n), ("自己的", f"hand__{n}")):
            m = char.comb(name, FUNC[n][1], ins.split(), "tt", [0.06], [8.0])
            pick = lambda e, what: max(a[e][what][0][0] for a in m["arcs"])
            en = sum(a["rise"]["energy"][0][0] + a["fall"]["energy"][0][0] for a in m["arcs"]) / len(m["arcs"])
            row[who] = sites(name if who == "自己的" else n), pick("rise", "delay"), pick("fall", "delay"), sum(m["cap"].values()) / len(m["cap"]), en
            r = row[who]
            print(f"  {n + ' ' + who:<12}{r[0]:>3}{r[1]:>9.0f}{r[2]:>9.0f}{r[3]:>13.2f}{r[4]:>13.1f}", flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["gates"]:
        gates()
    elif a[:1] == ["foundry"]:
        foundry(a[1] if len(a) > 1 else "tt")
    else:
        sys.exit(__doc__)
