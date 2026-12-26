#!/usr/bin/env python3
"""给网页准备数据：部件用的黑白图、页面上的插图、几张表和曲线。输出都是一行 JSON。

    python3 webdata.py board count4 25        一块板每一层的图、孔、网表；最后一个数是每毫米几个像素
    python3 webdata.py pics                   插图：小板的成品、分三步画的正面铜、六种事故
    python3 webdata.py window                 钻孔偏 0 – 0.6 mm，各查出几处毛病
    python3 webdata.py limits                 两块板各项最小的尺寸，和四家工厂的下限
"""
from __future__ import annotations

import base64
import json
import sys

import dfm
import etest
import factory
import gerber
from bitmap import Bitmap, png
from files import Files

DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"


def base36(n: int) -> str:
    return (base36(n // 36) if n > 35 else "") + DIGITS[n % 36]


def pack(b: Bitmap) -> str:
    """一行一行写，行之间用逗号。每行只写和上一行不同的几段：离上一段的末尾多远、有多长，36 进制。整行都一样就空着。"""
    out, above = [], 0
    for v in b.rows:
        at, said = 0, []
        for a, z in b.new([v ^ above]).runs(0):
            said += [base36(a - at), base36(z - a)]
            at = z
        out.append(" ".join(said))
        above = v
    return ",".join(out)


def data(board: str, res: int) -> dict:
    art = Files(board, res)
    keep = [*art.copper(), "SolderMask,Top", "SolderMask,Bot", "Legend,Top"]
    return {"name": art.name, "w": art.w, "h": art.h, "res": res, "copper": art.copper(),
            "layers": {**{f: pack(art.layer(f)) for f in keep}, "Profile": pack(art.outline())},
            "holes": [[round(x, 4), round(y, 4), round(d, 4)] for x, y, d in art.holes],
            "points": [[p.net, p.part, round(p.x, 5), round(p.y, 5), p.side, round(p.hole, 5), round(p.w, 5), round(p.h, 5), int(p.masked)] for p in art.points]}


def crop(b: Bitmap, x0: float, y0: float, x1: float, y1: float) -> Bitmap:
    r = b.res
    left, top, wide, high = round(x0 * r), b.H - round(y1 * r), round((x1 - x0) * r), round((y1 - y0) * r)
    return Bitmap(x1 - x0, y1 - y0, r, [v >> (b.W - left - wide) & ((1 << wide) - 1) for v in b.rows[top:top + high]])


def picture(layers: list[Bitmap], colors: list[str], box=None) -> dict:
    layers = [crop(q, *box) for q in layers] if box else layers
    return {"w": layers[0].W, "h": layers[0].H, "png": base64.b64encode(png(layers, colors)).decode()}


ACCIDENTS = [("正常", 0.0, 30.0), ("蚀刻 20 µm", 0.0, 20.0), ("蚀刻 200 µm", 0.0, 200.0), ("蚀刻 330 µm", 0.0, 330.0), ("钻偏 0.25 mm", 0.25, 30.0), ("钻偏 0.45 mm", 0.45, 30.0)]


def pics() -> dict:
    base, out = list(factory.STEPS), {}
    out["board"] = picture(*factory.picture(factory.make(Files(res=25), base)))
    art = Files(res=16)
    out["stages"] = [picture([gerber.paint([s for s in art.shapes(art.copper()[0]) if s.kind in kinds], art.blank())], ["#f3ead2", "#b8682f"])
                     for kinds in (("flash",), ("flash", "draw"), ("flash", "draw", "region"))]
    art, out["accidents"] = Files(res=40), []
    for name, dx, um in ACCIDENTS:                                     # 只做到退锡，铜看得最清楚
        b = factory.make(art, base[:base.index("退锡") + 1], (dx, 0.0), um)
        r = etest.check([b.cu["T"], b.cu["B"]], [(x, y, d) for x, y, d, wall in b.holes if wall != "光"], b.points)
        out["accidents"].append({"name": name, "opens": len(r.opens), "shorts": len(r.shorts), "wide": max([len(s) for s in r.shorts], default=0),
                                 **picture([b.body, b.cu["T"]], ["#20242a", "#e3d3a4", "#b8682f"], (8.6, 6.4, 21.4, 16.4))})
    return out


def window() -> dict:
    """钻孔偏多少：铜环缺口的孔有几个，断路、短路各牵涉几个网络。"""
    art, out = Files(res=100), []
    for k in range(13):
        b = factory.make(art, list(factory.STEPS), (k / 20, 0.0))
        r = factory.test(b)
        ring = sum(any(q not in b.cu[s] for s in "TB" for q in etest.around(*h[:3], b.body.res)) for h in b.holes)
        out.append({"dx": k / 20, "ring": ring, "open": len(r.opens), "short": sum(len(s) for s in r.shorts)})
    return {"holes": len(art.holes), "rows": out}


def limits() -> dict:
    out = {}
    for board in ("count4", "core"):
        art = Files(board, 20)
        size, them = dfm.measure(art), dfm.makers(len(art.copper()))
        out[board] = {"size": {k: round(v[0], 4) for k, v in size.items()}, "names": dfm.RULES,
                      "makers": [{**m, "bad": dfm.judge(size, m), "say": dfm.verdict(dfm.judge(size, m))} for m in them]}
    return out


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__)
    d = data(sys.argv[2], int(sys.argv[3])) if what == "board" else {"pics": pics, "window": window, "limits": limits}[what]()
    print(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
