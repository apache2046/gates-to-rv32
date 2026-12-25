"""读 nextpnr 的报告（--report 写出来的 JSON），把最慢的那条路讲清楚。

    python3 path.py build/x.report             一段一段：花了多久，走到了哪里，在哪一格
    python3 path.py build/x.report --sum       同一个模块里的几段合成一行
    python3 path.py build/x.report --json      给网页画图用
"""
import json
import re
import sys
from pathlib import Path

KIND = {"clk-to-q": "出发", "source": "出发", "logic": "逻辑", "routing": "连线", "setup": "到达"}


def short(net: str) -> str:
    """u_soc.u_core.u_lsu.g_dc.u_dcache.hit_LUT4_Z_D → u_lsu.g_dc.u_dcache.hit"""
    net = re.sub(r"_(LUT4|TRELLIS|CCU2C|PFUMX|L6MUX21|DP16KD|SB|MULT|WD|DIA|DOB|DOA)\w*.*$", "", net.replace("$auto$", "").replace("u_soc.", ""))
    net = re.sub(r"^u_core\.", "", net)
    return re.sub(r"_(Z|D|C|B|A)(_\d+)?$", "", net)


def load(path: str) -> dict:
    r = json.loads(Path(path).read_text(encoding="utf-8"))
    paths = [p for p in r["critical_paths"] if "async" not in p["from"] and "async" not in p["to"]] or r["critical_paths"]
    p, t, out = paths[0]["path"], 0.0, []
    for s in p:
        t += s["delay"]
        out.append({"kind": s["type"], "ns": s["delay"], "at": t, "net": short(s.get("net", s["to"]["cell"])), "cell": s["to"]["cell"], "loc": s["to"]["loc"], "from": s["from"]["loc"], "port": s["to"]["port"]})
    return {"fmax": min(f["achieved"] for f in r["fmax"].values()), "total": t, "steps": out, "used": {k: v["used"] for k, v in r["utilization"].items() if v["used"]}}


def module(net: str) -> str:
    return re.sub(r"\[\d+\]", "", net)


def summary(d: dict) -> list[dict]:
    """连着的几段如果说的是同一个信号（去掉下标），合成一行"""
    rows = []
    for s in d["steps"]:
        name = module(s["net"])
        if rows and rows[-1]["net"] == name:
            rows[-1]["ns"] += s["ns"]
            rows[-1]["wire"] += s["ns"] if s["kind"] == "routing" else 0
        else:
            rows.append({"net": name, "ns": s["ns"], "wire": s["ns"] if s["kind"] == "routing" else 0.0, "loc": s["loc"]})
    return rows


if __name__ == "__main__":
    d = load(sys.argv[1])
    logic = sum(s["ns"] for s in d["steps"] if s["kind"] != "routing")
    if "--json" in sys.argv:
        print(json.dumps({**d, "rows": summary(d), "logic": logic}, ensure_ascii=False))
    elif "--sum" in sys.argv:
        t = 0.0
        for r in summary(d):
            t += r["ns"]
            print(f"{r['ns']:6.2f}  {t:6.2f} ns  其中连线 {r['wire']:5.2f}  {r['net']}")
    else:
        for s in d["steps"]:
            print(f"{KIND.get(s['kind'], s['kind'])}  {s['ns']:5.2f}  {s['at']:6.2f} ns  ({s['loc'][0]:2d},{s['loc'][1]:2d})  {s['net']}")
    if "--json" not in sys.argv:
        print(f"最高频率 {d['fmax']:.1f} MHz；这条路 {d['total']:.2f} ns = 逻辑 {logic:.2f} + 连线 {d['total'] - logic:.2f}，穿过 {sum(s['kind'] == 'logic' for s in d['steps'])} 级逻辑")
