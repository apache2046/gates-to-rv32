"""一步叫 improve_placement，却让线布不通：同一份网表，填充率三成，有它和没有它各布一次线。

    python3 lump.py          做过的不重做（网表和脚本都没有变，就读上次的日志）；第一次要半个多小时，要 LibreLane

网表是工具照 256 行的表做出来的 S 盒里最小的那份：线多，最容易看出差别。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import cellnet as C  # noqa: E402
import pnr  # noqa: E402
import toolside as T  # noqa: E402

WAYS = {"pull": ("有 improve_placement", {}), "spread": ("没有它，看着拥挤程度摆", {"improve": False, "routable": True})}


def log_of(case: dict) -> str:
    """布线的日志。上次的网表和脚本跟这次一字不差，就不用再跑。"""
    d = pnr.OUT / case["name"]
    new = C.write(case["net"], d.with_name(case["name"] + "_net.v")).read_text(encoding="utf-8")
    d.with_name(case["name"] + "_net.v").unlink()
    same = all((d / f).exists() for f in ("result.json", "net.v", "run.tcl")) and (d / "net.v").read_text(encoding="utf-8") == new and (d / "run.tcl").read_text(encoding="utf-8") == "\n".join(pnr.script(case, case["net"])) + "\n"
    if not same:
        pnr.run(case)
    return (d / "run.log").read_text(encoding="utf-8", errors="replace")


def main() -> None:
    r = min(T.sweep("sbox_table", "asic/hand/structure/rtl/sbox_table.sv", "sbox"), key=lambda r: (r["area"], r["delay"]))
    m = {**r["net"], "top": "sbox"}
    print(f"照表做的 S 盒，{len(m['cells'])} 个单元，填充率三成。布线器每来回一遍，还剩几处短路和间距不够：")
    for way, (say, option) in WAYS.items():
        text = log_of({"name": f"structure_lump_{way}", "net": m, "util": 0.3, "rc": "lef", **option, "period": round(r["delay"] * 1.3), "repair": True, "threads": 1, "iters": 9})
        print(f"  {say}：" + " ".join(re.findall(r"Number of violations = (\d+)", text)), flush=True)


if __name__ == "__main__":
    main()
