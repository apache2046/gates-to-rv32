#!/usr/bin/env python3
"""布线器：从 out/ 里的 board.json 出发，重新布 count4 和 core，要和 out/ 里收着的 routes.json 一模一样，
再由 lib/drc.py 独立检查。不需要 KiCad。

    router.py [板名 …]          不写就是 count4 core

检查自己也要受检查：把布好的线弄坏三次，每次都必须报出来。
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib import board, drc, router, walls  # noqa: E402


def spoiled(res):
    """三种弄坏的办法：(名字, 弄坏了的布线, 应当报的词)。"""
    long = max(res["tracks"], key=lambda t: abs(t["a"][0] - t["b"][0]))
    ghost = {**long, "net": "/别的网络"}
    yield "最长的一段上叠着别的网络的线", {**res, "tracks": [*res["tracks"], ghost]}, "间距"
    names = [t["net"] for t in res["tracks"]]
    most = max(sorted(set(names)), key=names.count)
    wide = [{**t, "width": t["width"] + 0.5} if t["net"] == most else t for t in res["tracks"]]
    yield f"{most} 的线都加宽 0.5 mm", {**res, "tracks": wide}, "间距"
    yield "最长的一段擦掉了", {**res, "tracks": [t for t in res["tracks"] if t is not long]}, "没有连上"


def main() -> int:
    bad = 0
    for name in sys.argv[1:] or ["count4", "core"]:
        b = board.load(name)
        d, kept = (json.loads((b.OUT / f).read_text(encoding="utf-8"))
                   for f in ("board.json", "routes.json"))
        rules = board.rules(b), b.PATTERNS, b.PLANES
        t0 = time.time()
        r = router.Router(walls.Walls(d, *rules, b.VIAS, b.WIRES, b.GRID), b.HURRY,
                          say=lambda *_: None)
        done = r.run()
        res = r.result()
        found = drc.judge(d, res, *rules)
        same = res == kept                             # 哪个版本的 Python、哪台电脑来布，都应当一样
        ok = done and same and not found
        bad += not ok
        print(f"{'PASS' if ok else 'FAIL'}  布线 {name}：{len(r.nets)} 个网络，{len(r.log)} 轮，"
              f"{time.time() - t0:.0f} s，{len(res['tracks'])} 段线，{len(res['vias'])} 个过孔；"
              f"和收着的{'一样' if same else '不一样'}，独立检查报了 {len(found)} 处", flush=True)
        print("\n".join("  " + t for t in found[:5]), end="\n" if found else "")
        for what, broken, word in spoiled(res):
            hits = [t for t in drc.judge(d, broken, *rules) if word in t]
            bad += not hits
            print(f"  {'抓住了' if hits else '漏掉了'}  {what}：{(hits or ['什么也没有报'])[0]}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
