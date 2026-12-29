#!/usr/bin/env python3
"""sky130 的另外几套标准单元库：同样的几个单元，高多少、快多少、漏多少。

    python3 sisters.py                  五套 1.8 V 的库在同一个工艺角下排成一张表（make sisters）
    python3 sisters.py --corner ss      换成慢角（1.60 V，100 °C），多一套 lp
    python3 sisters.py --chain          同一个小电路（18 格的全加器连成进位链）在每套库里各要多久
    python3 sisters.py --leak           inv_1 两种状态各漏多少：各库文件里写的，和用同一套晶体管模型仿真的（make sisters-leak）
    python3 sisters.py --leak-measure   重新仿真一遍，写进 data/leak.json（要完整的 sky130 工艺包：python3 tools/setup.py --gds）
    python3 sisters.py --json           给画图的脚本用
    python3 sisters.py --fetch          重新从 GitHub 下载原始文件（约 18 MB，进 build/sisters），再生成 data/sisters.json

data/sisters.json 是从各库公开的 .lib.json 里摘出来的：六个单元，每张表只留用得到的几行几列，数字照抄，没有插值。
hd 就是这本书一直用的那一套，直接读装好的 .lib。
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request

from lib import B, HERE, delay, energy, inputs, load
from mini import Mini

SHA = {"hs": "1d051f49bfe4e2fe9108d702a8bc2e9c081005a4", "ms": "ae1b7f68821505cf2d93d9d44cce5ece22710fad", "ls": "4f549e30dd91a1c264f8895e07b2872fe410a8c2",
       "lp": "e2c1e0646999163d35ea7b2521c3ec5c28633e63", "hdll": "0694bd23893de20f5233ef024acf6cca1e750ac6", "hvl": "4fd4f858d16c558a6a488b200649e909bb4dd800"}
CELLS = ["inv_1", "nand2_1", "nor2_1", "a21oi_1", "o21ai_1", "dfxtp_1"]
# 有的库只公布了带噪声模型的那一份典型角，延迟表是一样的用法
FILES = {"hs": {"tt": "tt_025C_1v80_ccsnoise", "ss": "ss_100C_1v60"}, "ms": {"tt": "tt_025C_1v80_ccsnoise", "ss": "ss_100C_1v60"}, "ls": {"tt": "tt_025C_1v80_ccsnoise", "ss": "ss_100C_1v60"},
         "lp": {"ss": "ss_100C_1v60"}, "hdll": {"tt": "tt_025C_1v80", "ss": "ss_100C_1v60"}, "hvl": {"tt": "tt_025C_3v30"}}
DERATE = {"hdll": 0.75}                 # 库文件开头的 slew_derate_from_library：表里的转换时间要乘上它，才是 20% 到 80%
VOLT = {"tt": 1.8, "ss": 1.6}
SITE = {"hd": (0.46, 2.72), "hdll": (0.46, 2.72), "hs": (0.48, 3.33), "ms": (0.48, 3.33), "ls": (0.48, 3.33), "lp": (0.48, 3.33), "hvl": (0.48, 4.07)}
# N 管、P 管用哪种阈值，P 管的沟道多长（µm）：照各库 inv_1 的 .spice 抄。文档里的表和它有出入，以网表为准
WIDTH = {"hs": (0.74, 1.12), "ms": (0.74, 1.12), "ls": (0.74, 1.12), "hd": (0.65, 1.0), "hdll": (0.65, 1.0)}      # inv_1 的 N 管、P 管多宽（µm），照同一批 .spice 抄
FETS = {"hs": ("低", "普通", 0.15), "ms": ("低", "普通", 0.18), "ls": ("普通", "高", 0.15), "lp": ("普通", "高", 0.15), "hd": ("普通", "高", 0.15), "hdll": ("普通", "高", 0.18)}


# ───────────────────────── 下载和摘录 ─────────────────────────
def get(lib: str, name: str) -> str | None:
    f = B / "sisters" / lib / name
    if not f.exists():
        u = f"https://raw.githubusercontent.com/google/skywater-pdk-libs-sky130_fd_sc_{lib}/{SHA[lib]}/cells/{name.split('__')[1].split('.')[0].rsplit('_', 1)[0]}/{name}"
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(3):
            try:
                with op.open(urllib.request.Request(u, headers={"User-Agent": "svlab-setup"}), timeout=60) as r:
                    data = r.read()
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(data)
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return None
            except OSError:
                time.sleep(2)
        else:
            sys.exit(f"下载失败：{u}")
    return f.read_text(encoding="utf-8")


def near(xs: list[float], want: list[float]) -> list[int]:
    return sorted({min(range(len(xs)), key=lambda i: abs(xs[i] - w)) for w in want})


def tab(t: dict, derate: float, is_time: bool, constraint: bool) -> dict:
    x, y, v = t["index_1"], t.get("index_2", []), t["values"]
    v = v if y else [v]
    i = near(x, [0.01, 0.06, 0.12, 0.3]) if y else [0]
    j = (near(y, [0.01, 0.06, 0.12, 0.3]) if constraint else near(y, [0, 0.003, 0.01, 0.02, 0.05])) if y else list(range(len(x)))
    k = derate if is_time else 1.0
    r = lambda q: float(f"{q:.5g}")
    if not y:
        return {"x": [r(a * derate) for a in x], "y": [], "v": [[r(a * k) for a in v[0]]]}
    return {"x": [r(x[a] * derate) for a in i], "y": [r(y[b] * (derate if constraint else 1)) for b in j], "v": [[r(v[a][b] * k) for b in j] for a in i]}


def convert(d: dict, short: str, derate: float) -> dict:
    """.lib.json 的一个单元 → lib.py 里那样的一个单元。"""
    many = lambda x: x if isinstance(x, list) else [x]
    base, drive = short.rsplit("_", 1)
    c = {"name": short, "short": short, "base": base, "drive": int(drive), "area": d["area"], "leakage": d["cell_leakage_power"], "pins": {}, "arcs": [], "power": [], "seq": [],
         "kind": "ff" if base.startswith("df") else "comb", "gating": None, "leak": [(x.get("when", ""), x["value"]) for x in many(d.get("leakage_power", []))]}
    for key, p in d.items():
        if not key.startswith("pin,"):
            continue
        name = key[4:]
        c["pins"][name] = {"dir": p["direction"], "cap": p.get("capacitance"), "rise": p.get("rise_capacitance"), "fall": p.get("fall_capacitance"), "function": p.get("function"),
                           "three_state": None, "clock": str(p.get("clock")).lower() == "true", "max_cap": p.get("max_capacitance"), "max_tran": p.get("max_transition")}
        for t in many(p.get("timing", [])):
            a = {"from": t.get("related_pin", ""), "to": name, "type": t.get("timing_type", "combinational"), "sense": t.get("timing_sense", ""), "when": t.get("when", "")}
            for k, v in t.items():
                q = k.split(",")[0]
                if q in ("cell_rise", "cell_fall", "rise_transition", "fall_transition", "rise_constraint", "fall_constraint") and isinstance(v, dict) and "values" in v:
                    a[q] = tab(v, derate, q.endswith("transition"), q.endswith("constraint"))
            c["arcs"].append(a)
        for w in many(p.get("internal_power", [])):
            pw = {"pin": name, "from": w.get("related_pin", ""), "when": w.get("when", "")}
            for k, v in w.items():
                q = k.split(",")[0]
                if q in ("rise_power", "fall_power") and isinstance(v, dict) and pw["from"]:
                    pw[q] = tab(v, derate, False, False)
            if "rise_power" in pw or "fall_power" in pw:
                c["power"].append(pw)
    # 有的库同一对引脚给了许多带条件的表，只留“不带条件”的那一张；没有就全留
    keep = []
    for a in c["arcs"]:
        same = [b for b in c["arcs"] if (b["from"], b["to"], b["type"], b["sense"]) == (a["from"], a["to"], a["type"], a["sense"])]
        if not a["when"] or all(b["when"] for b in same):
            keep.append(a)
    c["arcs"] = keep
    pk = []
    for a in c["power"]:
        same = [b for b in c["power"] if (b["pin"], b["from"]) == (a["pin"], a["from"])]
        if not a["when"] or all(b["when"] for b in same):
            pk.append(a)
    c["power"] = pk
    return c


def fetch() -> int:
    out: dict = {}
    for lib, corners in FILES.items():
        for corner, tag in corners.items():
            for c in CELLS if lib != "hvl" else CELLS[:2]:
                text = get(lib, f"sky130_fd_sc_{lib}__{c}__{tag}.lib.json")
                if text:
                    out.setdefault(lib, {}).setdefault(corner, {})[c] = convert(json.loads(text), c, DERATE.get(lib, 1.0))
            print(lib, corner, " ".join(out[lib][corner]))
    f = HERE / "data/sisters.json"
    f.write_text("{\n" + ",\n".join(f'"{k}":{json.dumps(v, separators=(",", ":"))}' for k, v in out.items()) + "\n}\n", encoding="utf-8")
    print(f"{f.relative_to(HERE)}：{f.stat().st_size:,} 字节")
    return 0


# ───────────────────────── 比 ─────────────────────────
def libs(corner: str = "tt") -> dict:
    d = json.loads((HERE / "data/sisters.json").read_text(encoding="utf-8"))
    out = {"hd": load(corner)}
    out |= {k: v[corner] for k, v in d.items() if corner in v and k != "hvl"}
    return {k: out[k] for k in ("hs", "ms", "ls", "lp", "hd", "hdll") if k in out}


def fo4(L: dict) -> tuple[float, float]:
    """一个 inv_1 带四个 inv_1，输入是上一级同样的反相器送来的边沿。返回（平均延迟, 输出的边沿），ps。"""
    c = L["inv_1"]
    cap, sr, sf = 4 * c["pins"]["A"]["cap"], 0.05, 0.05
    for _ in range(30):                                  # 边沿一级一级传下去，几级之后就不再变
        a, b = delay(c, "A", "Y", sf, cap), delay(c, "A", "Y", sr, cap)
        sr, sf = a["trise"], b["tfall"]
    return 1000 * (a["rise"] + b["fall"]) / 2, 1000 * (sr + sf) / 2


SLICE = "r{i} = nor2_1(a{i}, b{i}); p{i} = a21oi_1(a{i}, b{i}, r{i}); n{i} = nand2_1(p{i}, {c}); s{i} = o21ai_1(p{i}, {c}, n{i}); {d} = o21ai_1(a{i}, b{i}, n{i})"


def chain(L: dict, n: int = 24) -> tuple[float, float]:
    """18 格的全加器连成进位链：（每一位多久 ps, 每一位多大 µm²）。"""
    m = lambda k: Mini("; ".join(SLICE.format(i=i, c=f"c{i}", d=f"c{i + 1}") for i in range(k)), L)
    a, b = m(n), m(8)
    return (a.delay() - b.delay()) / (n - 8), sum(c["area"] for c, _, _ in a.cells) / n


def leak_measure() -> int:
    """五只反相器，管子的种类和尺寸各照各的库，模型用同一套：完整工艺包里分段的那一份（低阈值、普通阈值的管子只有它有）。"""
    import subprocess
    from extract import REF
    lib = REF.parents[1] / "libs.tech/ngspice/sky130.lib.spice"
    if not lib.exists():
        sys.exit("没有安装完整的 sky130 工艺包：python3 tools/setup.py --gds")
    kind = {"N": {"低": "nfet_01v8_lvt", "普通": "nfet_01v8"}, "P": {"普通": "pfet_01v8", "高": "pfet_01v8_hvt"}}
    out = {}
    for k, (wn, wp) in WIDTH.items():
        n, p, lp = FETS[k]
        fet = lambda i, m, w, l, rail: f"X{i} y a {rail} {rail} sky130_fd_pr__{m} w={w} l={l} ad={0.265 * w:.4g} as={0.265 * w:.4g} pd={2 * w + 0.53:.4g} ps={2 * w + 0.53:.4g}"
        (B / f"leak_{k}.sp").write_text("\n".join([f"* {k} inv_1", f'.lib "{lib}" tt', ".temp 25", "vdd vdd 0 1.8", "va a 0 0", fet(1, kind["P"][p], wp, lp, "vdd"), fet(2, kind["N"][n], wn, 0.15, "0"),
                                                   ".control", "option gmin=1e-18 abstol=1e-18 reltol=1e-5", *(t for v in (0, 1.8) for t in (f"alter va = {v}", "op", "let p = -i(vdd)*1.8e12", 'echo "ROW $&p"')), ".endc", ".end", ""]), encoding="utf-8")
        r = subprocess.run(["ngspice", "-b", f"build/leak_{k}.sp"], cwd=HERE, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)
        out[k] = [round(float(t.split()[1]), 3) for t in r.stdout.splitlines() if t.startswith("ROW ")]
        if len(out[k]) != 2:
            sys.exit(f"{k}：ngspice 没有给出两个数\n" + (r.stdout + r.stderr)[-800:])
    (HERE / "data/leak.json").write_text(json.dumps(out) + "\n", encoding="utf-8")
    return leak()


def leak() -> int:
    sim = json.loads((HERE / "data/leak.json").read_text(encoding="utf-8"))
    print("inv_1 的漏电，pW（典型角，1.80 V，25 °C）。A = 0 时关着的是 N 管，A = 1 时关着的是 P 管")
    print("  库    阈值 N / P   P 沟道 µm      库文件：A = 0    A = 1    平均      同一套模型仿真：A = 0    A = 1    平均")
    for k, L in libs().items():
        c, (n, p, long), s = L["inv_1"], FETS[k], sim[k]
        w = {x.replace("(", "").replace(")", ""): 1000 * v for x, v in c["leak"]}
        file = f"{w['!A']:>18.2f}{w['A']:>9.2f}{1000 * c['leakage']:>8.1f}" if w else "            没有给，写的是 0       "
        print(f"  {k:<5} {n + ' / ' + p}{' ' * (10 - 2 * len(n + p))}{long:>7.2f}{file}{s[0]:>25.2f}{s[1]:>9.2f}{sum(s) / 2:>8.1f}")
    return 0


def rows(corner: str = "tt") -> list[dict]:
    out, v = [], VOLT[corner]
    sim = json.loads((HERE / "data/leak.json").read_text(encoding="utf-8")) if corner == "tt" else {}
    for k, L in libs(corner).items():
        inv, nd = L["inv_1"], L["nand2_1"]
        d, s = fo4(L)
        load4 = 4 * inv["pins"]["A"]["cap"]
        out.append({"lib": k, "fets": FETS[k], "height": SITE[k][1], "nand2": nd["area"], "cin": 1000 * inv["pins"]["A"]["cap"], "fo4": d, "slew": s,
                    "leak": 1000 * inv["leakage"] or None, "leak_sim": sum(sim[k]) / 2 if k in sim else None, "energy": 1000 * (energy(inv, "A", "Y", s / 1000, load4) + load4 * v * v),
                    "q": None if "dfxtp_1" not in L else 1000 * max(delay(L["dfxtp_1"], "CLK", "Q", 0.05, 0.005)[e] for e in ("rise", "fall")), "chain": chain(L)})
    return out


def main(argv: list[str]) -> int:
    if "--fetch" in argv:
        return fetch()
    if "--leak-measure" in argv:
        return leak_measure()
    if "--leak" in argv:
        return leak()
    corner = argv[argv.index("--corner") + 1] if "--corner" in argv else "tt"
    rs = rows(corner)
    if "--json" in argv:
        print(json.dumps(rs, ensure_ascii=False))
        return 0
    what = {"tt": "典型角，1.80 V，25 °C", "ss": "慢角，1.60 V，100 °C"}[corner]
    if "--chain" in argv:
        print(f"18 格的全加器连成 24 位的进位链，没有算连线（{what}）")
        print("  库     每位延迟 ps   每位面积 µm²")
        for r in rs:
            print(f"  {r['lib']:<6}{r['chain'][0]:>9.0f}{r['chain'][1]:>14.1f}")
        return 0
    print(f"{what}。FO4：一个 inv_1 带四个 inv_1")
    print("  库    阈值 N / P   P 沟道 µm  行高 µm  nand2_1 µm²  输入 fF   FO4 ps   来回一次 fJ   inv_1 漏电 pW   时钟到 Q ps")
    for r in rs:
        n, p, long = r["fets"]
        print(f"  {r['lib']:<5} {n + ' / ' + p}{' ' * (10 - 2 * len(n + p))}{long:>7.2f}{r['height']:>10.2f}{r['nand2']:>12.2f}{r['cin']:>11.2f}{r['fo4']:>9.1f}{r['energy']:>12.1f}"
              + (f"{r['leak']:>15.1f}" if r["leak"] else "     文件里没给") + (f"{r['q']:>15.0f}" if r["q"] else "   没有这个单元"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
