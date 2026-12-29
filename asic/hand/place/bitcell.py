#!/usr/bin/env python3
"""两个 a21oi_1 互相咬住，当一位锁存器用，靠得住吗？库里没有给这种用法写过时序，自己用 ngspice 量。

    python3 bitcell.py            五个工艺角：写得进去吗，写脉冲最短多宽，关上以后数据线怎么动都不影响存的值
    python3 bitcell.py --json     同样的数，给别的程序用
    python3 bitcell.py --broken   故意弄错：数据线在脉冲里翻转、少接一根反馈线，检查要能发现

电路：  n = !(d·g | q)      q = !(dn·g | n)      dn 是 d 的反相
负载：  n 接两个读口的 o22ai_1，加 6 µm 的线；q 只接回 n 那个门，加 4 µm 的线。
没有算单元内部的连线电容（单元网表里没有），所以延迟会比库里的偏小，这里只看写不写得进、守不守得住，和各个角之间的比例。
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "lib"))
import pnr  # noqa: E402

B = HERE / "build" / "spice"
CORNERS = {"tt": (1.80, 25), "ss": (1.60, 100), "ff": (1.95, -40), "sf": (1.80, 25), "fs": (1.80, 25)}
INIT = "set ngbehavior=hsa\nset skywaterpdk\nset ng_nomodcheck\nset num_threads=1\noption noinit\noption klu\n"
MODELS = ROOT / ".tools/pdk/sky130_spice"


def cells(*names: str) -> str:
    text = (pnr.ref() / "spice/sky130_fd_sc_hd.spice").read_text(encoding="utf-8")
    out = "\n".join(re.search(rf"^\.subckt sky130_fd_sc_hd__{n} .*?^\.ends", text, re.M | re.S)[0] for n in names)
    return re.sub(r"\b([wl])=([\d.e+]+)u", lambda m: f"{m[1]}={float(m[2]) / 1e6:g}", out)            # 模型以 µm 为单位


def spice(name: str, corner: str, body: str, control: str) -> dict:
    v, temp = CORNERS[corner]
    B.mkdir(parents=True, exist_ok=True)
    (B / ".spiceinit").write_text(INIT, encoding="utf-8")
    exe = shutil.which("ngspice") or next((p for p in ("/opt/homebrew/bin/ngspice", "/usr/local/bin/ngspice") if Path(p).exists()), None)
    if not exe:
        sys.exit("没有找到 ngspice：macOS 运行 brew install ngspice，Ubuntu 运行 sudo apt install ngspice")
    deck = f"* {name}\n.include \"{MODELS}/models_{corner}.spice\"\n{cells('a21oi_1', 'o22ai_1')}\n.temp {temp}\nvdd vdd 0 {v}\n{body}\n.control\n{control}\n.endc\n.end\n"
    (B / f"{name}.sp").write_text(deck, encoding="utf-8")
    r = subprocess.run([exe, "-b", f"{name}.sp"], cwd=B, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=900)
    bad = re.search(r"unknown (subckt|model)|could not find|Timestep too small|fatal", r.stdout + r.stderr, re.I)
    if r.returncode or bad:
        sys.exit(f"ngspice 出错（{B / name}.sp）：\n" + (r.stdout + r.stderr)[-800:])
    return {m[1]: float(m[2]) for m in re.finditer(r"^R_(\w+) = *([-+\d.eE]+)", r.stdout, re.M)}


GATE = "sky130_fd_sc_hd__"


def latch(feedback: str = "q") -> str:
    """一位锁存器和它的负载。feedback：接回 n 那个门的是哪根线。"""
    a = f"xn d g {feedback} 0 0 vdd vdd n {GATE}a21oi_1\nxq dn g n 0 0 vdd vdd q {GATE}a21oi_1\ncn n 0 1f\ncq q 0 0.7f\n"
    return a + "".join(f"xr{k} vdd n vdd vdd 0 0 vdd vdd y{k} {GATE}o22ai_1\n" for k in (1, 2))           # 选择线高：没有选中


def pwl(points: list[tuple[float, float]], v: float, edge: float = 0.05) -> str:
    """(时刻 ns, 0 或 1) → 折线，每次翻转 50 ps。"""
    out, last = [f"0 {points[0][1] * v}"], points[0][1]
    for t, x in points[1:]:
        out += [f"{t}n {last * v}", f"{t + edge}n {x * v}"]
        last = x
    return "pwl(" + " ".join(out) + ")"


def write(corner: str, bit: int, width: float, after: float = 0.03) -> dict:
    """先宽宽地写一个相反的值，再用 width ns 的脉冲写 bit；脉冲落到一半以后 after ns，数据线就翻回去。返回末尾的 q、n（占电源电压的几成）和延迟（ps）。"""
    v = CORNERS[corner][0]
    d = [(0, 1 - bit), (3, bit), (4 + width + after, 1 - bit)]                      # 两条斜坡一样长，所以两个“一半”也差 after
    body = latch() + f"vg g 0 {pwl([(0, 0), (1, 1), (2, 0), (4, 1), (4 + width, 0)], v)}\nvd d 0 {pwl(d, v)}\nvdn dn 0 {pwl([(t, 1 - x) for t, x in d], v)}\n"
    way, back = ("rise", "fall") if bit else ("fall", "rise")
    ctl = (f"tran 2p 9n\nmeas tran old find v(q) at=2.9n\nmeas tran qe find v(q) at=8.9n\nmeas tran ne find v(n) at=8.9n\n"
           f"echo \"R_old = $&old\"\necho \"R_q = $&qe\"\necho \"R_n = $&ne\"\n"
           f"meas tran tn trig v(g) val={v / 2} rise=2 targ v(n) val={v / 2} {back}=last td=3.5n\nmeas tran tq trig v(g) val={v / 2} rise=2 targ v(q) val={v / 2} {way}=last td=3.5n\n"
           f"echo \"R_tn = $&tn\"\necho \"R_tq = $&tq\"")
    r = spice(f"write_{corner}_{bit}_{round(1000 * width)}_{round(1000 * after)}", corner, body, ctl)
    good = abs(r["q"] / v - bit) < 0.02 and abs(r["n"] / v - (1 - bit)) < 0.02 and abs(r["old"] / v - (1 - bit)) < 0.02
    return {"ok": good, "tn": 1e12 * r.get("tn", 0), "tq": 1e12 * r.get("tq", 0), "q": r["q"] / v}


def narrow(corner: str, bit: int) -> float:
    """还写得进去的最窄脉冲，ps（脉冲在一半高度处的宽度），二分到 2 ps。"""
    lo, hi = 0.0, 0.6
    while hi - lo > 0.002:
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if write(corner, bit, mid)["ok"] else (mid, hi)
    return 1000 * hi


def late(corner: str, bit: int) -> float:
    """保持时间，ps：脉冲落到一半以后，数据至少还要稳住多久才存得住。负数表示提前翻走也行。"""
    lo, hi = -0.5, 0.2
    while hi - lo > 0.002:
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if write(corner, bit, 0.8, mid)["ok"] else (mid, hi)
    return 1000 * hi


def hold(corner: str, bit: int, feedback: str = "q") -> float:
    """写好以后脉冲关着，两根数据线来回翻 20 次，还故意让两根同时为高。返回 q 离开该有的值最远多少（占电源电压的几成）。"""
    v = CORNERS[corner][0]
    flips = [(3 + 0.3 * k, k % 2) for k in range(20)]
    late = [(t + (0.1 if k % 3 == 0 else 0), 1 - x) for k, (t, x) in enumerate(flips)]                  # 有时晚 100 ps，两根线会一起高或一起低
    body = latch(feedback) + f"vg g 0 {pwl([(0, 0), (1, 1), (2, 0)], v)}\nvd d 0 {pwl([(0, bit), *flips], v)}\nvdn dn 0 {pwl([(0, 1 - bit), *late], v)}\nve e 0 0\n"
    far = "min" if bit else "max"
    r = spice(f"hold_{corner}_{bit}_{feedback}", corner, body, f"tran 2p 10n\nmeas tran x {far} v(q) from=2.6n to=10n\necho \"R_x = $&x\"")
    return abs(r["x"] / v - bit)


def measure() -> dict:
    jobs = [(c, b) for c in CORNERS for b in (0, 1)]
    with ThreadPoolExecutor(3) as pool:
        wide = list(pool.map(lambda a: write(*a, 0.8), jobs))
        least = list(pool.map(lambda a: narrow(*a), jobs))
        stay = list(pool.map(lambda a: late(*a), jobs))
        kept = list(pool.map(lambda a: hold(*a), jobs))
    return {f"{c}{b}": {"ok": w["ok"], "tn": w["tn"], "tq": w["tq"], "pulse": p, "hold": s, "drift": h} for (c, b), w, p, s, h in zip(jobs, wide, least, stay, kept)}


def main(argv: list[str]) -> int:
    if "--broken" in argv:
        x = hold("tt", 1, "e")
        print(f"反馈线断开（接地）：数据线翻动时 q 偏离 {100 * x:.0f}% 的电源电压，{'查出来了' if x > 0.2 else '没有查出来'}")
        w = write("tt", 1, 0.03)
        print(f"脉冲只有 30 ps 宽：q 停在 {100 * w['q']:.0f}%，{'没有写进去，查出来了' if not w['ok'] else '居然写进去了'}")
        return 0 if x > 0.2 and not w["ok"] else 1
    r = measure()
    if "--json" in argv:
        print(json.dumps(r))
        return 0
    print("工艺角        写的值   脉冲到 n ps   脉冲到 q ps   最窄的脉冲 ps   保持时间 ps   关上以后 q 最多偏离")
    for c, (v, t) in CORNERS.items():
        for b in (0, 1):
            x = r[f"{c}{b}"]
            print(f"{c} {v:.2f}V {t:>4}°C   {b}{x['tn']:>13.0f}{x['tq']:>14.0f}{x['pulse']:>15.0f}{x['hold']:>14.0f}{100 * x['drift']:>17.1f}%" + ("" if x["ok"] else "   ★ 0.8 ns 的脉冲也写不进"))
    bad = [k for k, x in r.items() if not x["ok"] or x["drift"] > 0.05 or x["pulse"] > 500]
    print("PASS  每个工艺角都写得进、守得住" if not bad else f"FAIL  {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
