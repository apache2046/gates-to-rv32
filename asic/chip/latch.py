"""闩锁：每个反相器里都藏着一只晶闸管。什么时候点着，点着以后什么时候才灭。只用标准库。

    python3 latch.py                       往焊盘里灌 1 mA，抽头离源极从 2 到 40 µm：哪些锁住（ngspice，latch.sp；没有装就用自己的求解器）
    python3 latch.py --dist 5 --inj 4      换一个距离（µm）、换一个电流（mA）；还有 --vio 电源（V）、--long 灌多久（ns）、--temp 温度（°C）
    python3 latch.py map                   要灌多少才点得着，点着以后电源降到多低才灭（自己的求解器）
    python3 latch.py beta                  NPN 的放大倍数是假设的，换几个值看结论变不变
    python3 latch.py gain                  IHP 量过的 PNP，放大倍数是多少（要工艺库里的测量数据）
    python3 latch.py check                 自己的求解器和 ngspice 对一遍，网页上那个部件用的就是它

电路和 latch.sp 一模一样：两只晶体管、四个电阻、一个电容，外面再加一个往焊盘里灌电流的源。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from math import exp, inf
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from env import tool_env, which  # noqa: E402

WORK = HERE / "build" / "latch"
VT = 1.380649e-23 * 300.15 / 1.602176634e-19        # 27 °C 的热电压，25.9 mV

# 晶体管：饱和电流按每平方微米算。PNP 的两个数是 IHP 量出来的；NPN 的放大倍数 5 是假设，见正文的表
PNP = {"is": 1.66e-19, "bf": 1.1, "br": 0.1, "tf": 0.5e-9}
NPN = {"is": 4.56e-18, "bf": 5.0, "br": 0.1, "tf": 0.5e-9}
WELL, SUB = 950.0, 3000.0                            # N 阱和 P 阱的方块电阻，每方多少欧
WIDE, DEEP = 20.0, 0.5                               # 这一条有多宽；源极从前到后多深
GMIN = 1e-12                                         # 每个结旁边并一个很大的电阻，ngspice 也这样做：没有它，悬空的节点没有解


def grow(v: float) -> tuple[float, float]:
    """exp(v/VT) − 1 和它的斜率。电压超过 1 V 以后改成直线，免得试探解的时候溢出。"""
    if v < 1.0:
        e = exp(v / VT)
        return e - 1, e / VT
    e = exp(1.0 / VT)
    return e * (1 + (v - 1.0) / VT) - 1, e / VT


def solve(a: list[list[float]], b: list[float]) -> list[float]:
    """高斯消元，选主元。"""
    n = len(b)
    for k in range(n):
        p = max(range(k, n), key=lambda r: abs(a[r][k]))
        a[k], a[p], b[k], b[p] = a[p], a[k], b[p], b[k]
        for r in range(k + 1, n):
            f = a[r][k] / a[k][k]
            if f:
                for c in range(k, n):
                    a[r][c] -= f * a[k][c]
                b[r] -= f * b[k]
    for k in range(n - 1, -1, -1):
        b[k] = (b[k] - sum(a[k][c] * b[c] for c in range(k + 1, n))) / a[k][k]
    return b


class Thyristor:
    """五个节点的电压 x：阱（P 管源极底下）、阱的边上、衬底（N 管源极底下）、衬底靠阱的边上、焊盘。"""

    def __init__(self, dist: float, vio: float = 3.3, bn: float = NPN["bf"], bp: float = PNP["bf"]):
        w = WIDE
        self.vio, self.bn, self.bp = vio, bn, bp
        self.area = WIDE * DEEP
        self.res = [(None, 0, WELL * dist / w), (0, 1, WELL * 1 / w), (2, -1, SUB * dist / w), (2, 3, SUB * 1 / w)]
        self.x = [vio, vio, 0.0, 0.0, vio]
        self.q = self.charges(self.x)

    def volt(self, x: list[float], n) -> float:
        return self.vio if n is None else 0.0 if n == -1 else x[n]

    # 每只晶体管：（类型，集电极，基极，发射极）。None 是电源，-1 是地
    BJT = (("p", 3, 0, None), ("p", 3, 0, 4), ("n", 1, 2, -1))

    def charges(self, x: list[float]) -> list[float]:
        """存在三只晶体管基区里的电荷，和阱、衬底之间那个结电容里的电荷。"""
        out = []
        for kind, _, b, e in self.BJT:
            m = PNP if kind == "p" else NPN
            v = (self.volt(x, e) - self.volt(x, b)) * (1 if kind == "p" else -1)
            out.append(m["tf"] * m["is"] * self.area * grow(v)[0])
        return out + [0.2e-12 * (x[1] - x[3])]

    def junctions(self, x: list[float]) -> list[float]:
        """六个 PN 结各自正着加了多少伏。"""
        return [(self.volt(x, n) - self.volt(x, b)) * (1 if kind == "p" else -1) for kind, c, b, e in self.BJT for n in (e, c)]

    def step(self, inj: float, dt: float = inf) -> None:
        """往前走 dt 秒（inf 就是等它完全停下来）。每个节点流进来的电流之和要等于 0，用牛顿法逼近。"""
        x = self.x[:]
        for _ in range(400):
            f = [0.0] * 5
            j = [[0.0] * 5 for _ in range(5)]

            def flow(a, b, i, da, db):
                """电流 i 从节点 a 流到 b；da、db 是它对两头电压的斜率。"""
                for n, s in ((a, -1), (b, 1)):
                    if n is not None and n >= 0:
                        f[n] += s * i
                        for m, d in ((a, da), (b, db)):
                            if m is not None and m >= 0:
                                j[n][m] -= s * d

            for a, b, r in self.res:
                g = 1 / r
                flow(a, b, (self.volt(x, a) - self.volt(x, b)) * g, g, -g)
            q = self.charges(x)
            for k, (kind, c, b, e) in enumerate(self.BJT):
                m, bf, s = (PNP, self.bp, 1) if kind == "p" else (NPN, self.bn, -1)
                i0 = m["is"] * self.area
                vb = self.volt(x, b)
                on, don = grow(s * (self.volt(x, e) - vb))
                off, doff = grow(s * (self.volt(x, c) - vb))
                on, don, off, doff = on * i0, don * i0, off * i0, doff * i0
                vbe, vbc = s * (self.volt(x, e) - vb), s * (self.volt(x, c) - vb)
                ibe, dbe = on / bf + (on * m["tf"] - self.q[k]) / dt + GMIN * vbe, don / bf + don * m["tf"] / dt + GMIN
                ibc, dbc = off / m["br"] + GMIN * vbc, doff / m["br"] + GMIN
                for n1, n2, i, dd, vn in ((e, c, on, don, e), (e, b, ibe, dbe, e), (c, e, off, doff, c), (c, b, ibc, dbc, c)):
                    for n, sg in ((n1, -1), (n2, 1)):
                        if n is not None and n >= 0:
                            f[n] += sg * s * i
                            for mm, d in ((vn, dd), (b, -dd)):
                                if mm is not None and mm >= 0:
                                    j[n][mm] -= sg * d
            ic = (q[3] - self.q[3]) / dt
            flow(1, 3, ic, 0.2e-12 / dt, -0.2e-12 / dt)
            f[4] += inj
            d = solve(j, f[:])
            new, k = [a + b for a, b in zip(x, d)], 1.0
            for was, will in zip(self.junctions(x), self.junctions(new)):       # 结电压在 0.6 V 以上每次最多加 0.1 V，不然指数会冲过头
                if will > 0.6 and will - was > 0.1:
                    k = min(k, max(0.1, 0.6 - was) / (will - was))
            x = [a + k * b for a, b in zip(x, d)]
            if k == 1.0 and max(abs(v) for v in d) < 1e-9:
                break
        else:
            raise RuntimeError("没有收敛")
        self.x, self.q = x, self.charges(x)

    def supply(self) -> float:
        """从电源流进来多少安。"""
        i0 = PNP["is"] * self.area
        on = grow(self.vio - self.x[0])[0] * i0
        off = grow(self.x[3] - self.x[0])[0] * i0
        return (self.vio - self.x[0]) / self.res[0][2] + on * (1 + 1 / self.bp) - off


def pulse(t: float, inj: float, long: float) -> float:
    """和 latch.sp 里的 pulse 一样：100 ns 起，1 ns 升上去，停 long，1 ns 落下来。"""
    return inj * max(0.0, min(1.0, (t - 100e-9) / 1e-9, (102e-9 + long - t) / 1e-9))


def run(dist: float, inj: float, vio: float = 3.3, long: float = 100e-9, dt: float = 0.5e-9, end: float = 600e-9, **kw) -> list[tuple]:
    """瞬态仿真：每一步记下（时刻，电源电流，衬底抬高多少，阱压低多少，焊盘电压）。"""
    c, out = Thyristor(dist, vio, **kw), []
    for k in range(round(end / dt) + 1):
        c.step(pulse(k * dt, inj, long), dt)
        out.append((k * dt, c.supply(), c.x[2], vio - c.x[0], c.x[4]))
    return out


def latched(dist: float, inj: float, **kw) -> bool:
    return run(dist, inj, **kw)[-1][1] > 1e-5


def trigger(dist: float, top: float = 1.0, **kw) -> float | None:
    """至少灌多少安才锁得住。灌到 top 还锁不住，就返回 None。"""
    if not latched(dist, top, **kw):
        return None
    lo, hi = 1e-6, top
    while hi / lo > 1.01:
        mid = (lo * hi) ** 0.5
        lo, hi = (lo, mid) if latched(dist, mid, **kw) else (mid, hi)
    return hi


def holding(dist: float, vio: float = 3.3, **kw) -> tuple[float, float] | None:
    """先用很大的电流把它点着，再把电源一点一点往下降：灭掉之前最低到多少伏、多少安。"""
    c, last = Thyristor(dist, vio, **kw), None
    for k in range(400):
        c.step(0.2 if k < 100 else 0.0, 0.5e-9)
    while c.supply() > 1e-6:
        last = (c.vio, c.supply())
        c.vio -= 0.005
        try:
            c.step(0)
        except RuntimeError:
            break
    return last


# ───────────────────────────────── ngspice ─────────────────────────────────
def spice(dist: float, inj: float, vio: float = 3.3, long: float = 100e-9, temp: float = 27) -> dict:
    """换掉 latch.sp 里的几个数，跑一次 ngspice。电流单位是毫安。"""
    if not which("ngspice"):
        sys.exit("没有 ngspice：macOS 上 brew install ngspice，Ubuntu 上 sudo apt install ngspice")
    WORK.mkdir(parents=True, exist_ok=True)
    tag = f"d{dist:g}_i{inj * 1e3:g}_v{vio:g}_l{long * 1e9:g}_t{temp:g}"
    text = (HERE / "latch.sp").read_text(encoding="utf-8")
    new, n = re.subn(r"^\.param vio=.*$", f".param vio={vio:g} dist={dist:g} inj={inj:g} long={long:g}", text, count=1, flags=re.M)
    assert n == 1
    new = new.replace("build/latch/latch.txt", f"{tag}.txt").replace("\n.tran", f"\n.temp {temp:g}\n.tran", 1)
    (WORK / f"{tag}.sp").write_text(new, encoding="utf-8")
    r = subprocess.run(["ngspice", "-b", f"{tag}.sp"], cwd=WORK, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode("utf-8", "replace")
    got = {m[1]: float(m[2]) for m in re.finditer(r"^(\w+)\s+=\s+([-+\d.eE]+)", out, re.M)}
    if "after" not in got:
        sys.exit("ngspice 没有算完：\n" + "\n".join(out.strip().splitlines()[-5:]))
    got["wave"] = [[float(x) for x in t.split()] for t in (WORK / f"{tag}.txt").read_text(encoding="utf-8").splitlines() if t.strip()]
    return got


def many(jobs: list[dict]) -> list[dict]:
    with ThreadPoolExecutor(4) as ex:
        return [f.result() for f in [ex.submit(spice, **j) for j in jobs]]


def own(dist: float, inj: float, vio: float, long: float, temp: float) -> dict:
    """同样的问题，交给自己的求解器。它只会算 27 °C。"""
    m = run(dist, inj, vio, long)
    return {"vsub": max(x[2] for x in m), "after": m[-20][1] * 1e3}


def table(dists: list[float], a: argparse.Namespace) -> int:
    jobs = [{"dist": d, "inj": a.inj / 1e3, "vio": a.vio, "long": a.long / 1e9, "temp": a.temp} for d in dists]
    print(f"电源 {a.vio:g} V，往焊盘里灌 {a.inj:g} mA，灌 {a.long:g} ns，{a.temp:g} °C")
    if not which("ngspice") and a.temp == 27:
        print("（没有 ngspice，改用自己的求解器）")
    rows = many(jobs) if which("ngspice") or a.temp != 27 else [own(**j) for j in jobs]
    print("抽头离源极   阱 / 衬底到抽头的电阻   衬底最多抬高   灌完 390 ns 以后，电源还在流")
    for d, r in zip(dists, rows):
        after = 0.0 if r["after"] < 0.005 else r["after"]
        print(f"{d:7g} µm      {WELL * d / WIDE:6.0f} / {SUB * d / WIDE:5.0f} Ω          {r['vsub']:5.2f} V        {after:6.1f} mA   {'锁住了' if after else '自己恢复了'}")
    return 0


DISTS = (0.5, 1, 2, 5, 10, 20, 40)


def mapping() -> int:
    print("抽头离源极   至少灌多少才锁得住    锁住以后，电源降到多少才灭    同样的结构接 1.2 V")
    for d in DISTS:
        a, h, low = trigger(d), holding(d), trigger(d, vio=1.2)
        print(f"{d:7g} µm   " + (f"{a * 1e3:8.2f} mA" if a else "   灌 1 A 也锁不住") + (f"              {h[0]:5.2f} V" if a and h else "")
              + ("                " if a else "                                ") + ("锁不住" if low is None else "也会锁住"))
    return 0


def beta() -> int:
    """假设的那个数换一换：结论靠不靠它。"""
    print("NPN 的放大倍数    抽头 2 µm：要灌多少     20 µm：要灌多少     （PNP 的取 1.1）")
    for b in (0.5, 1, 2, 5, 10, 40):
        cells = [trigger(d, bn=b) for d in (2, 20)]
        print(f"{b:9g}        " + "       ".join(f"{c * 1e3:8.2f} mA  " if c else "  怎样都锁不住" for c in cells))
    return 0


def gain() -> int:
    """IHP 公开的测量数据里，有 15 只 P+ / N 阱 / 衬底的晶体管。基极电压每次改 20 mV，记下基极和集电极的电流。"""
    import chip
    files = sorted((chip.PDK_ROOT / chip.PDK / "libs.doc/meas/pnpMPA").glob("fg_vcb0_*_DUT*.mdm"), key=lambda f: int(f.stem.split("DUT")[1]))
    if not files:
        print("跳过：装的工艺库里没有测量数据。录下来的结果：make rec W=pnp")
        return 0
    good, bad = [], []
    for f in files:
        rows = [[float(x) for x in t.split()] for t in f.read_text(encoding="latin-1").split("BEGIN_DB")[1].splitlines() if re.match(r"\s*-?\d", t)]
        at = {round(-vb, 2): ic / ib for vb, _, ib, ic in rows if ib}
        (good if at[0.7] > 0.1 else bad).append((f.stem.split("_")[-1], [at[v] for v in (0.6, 0.7, 0.8, 0.9)]))
    print("P+ / N 阱 / 衬底的晶体管，27 °C：放大倍数 = 集电极电流 ÷ 基极电流\n           0.6 V   0.7 V   0.8 V   0.9 V")
    for name, b in good:
        print(f"  {name:<8}" + "".join(f"{x:6.2f}  " for x in b))
    b7 = [b[1] for _, b in good]
    print(f"0.7 V 时 {len(good)} 只在 {min(b7):.2f} – {max(b7):.2f} 之间，正中间的一只 {sorted(b7)[len(b7) // 2]:.2f}" + (f"；另有 {len(bad)} 只是坏的，没有算进去" if bad else ""))
    return 0


def check() -> int:
    """两边解的是同一组方程，应当对得上；再各改坏一处，确认不是怎样都对得上。"""
    cases = [(d, i, v) for d in (2, 5, 20) for i in (0.5e-3, 2e-3, 8e-3) for v in (1.2, 3.3)]
    ng = many([{"dist": d, "inj": i, "vio": v} for d, i, v in cases])

    def apart(**kw) -> tuple[float, float, int]:
        """停稳以后的电流、灌的时候的电流，最多各差多少毫安；有几组连锁没锁住都不一样。"""
        still, moving, wrong = 0.0, 0.0, 0
        for (d, i, v), r in zip(cases, ng):
            m = run(d, i, v, **kw)
            during, after = m[390][1] * 1e3, m[-20][1] * 1e3
            still, moving = max(still, abs(after - r["after"])), max(moving, abs(during - r["during"]))
            wrong += (after > 0.01) != (r["after"] > 0.01)
        return still, moving, wrong

    still, moving, wrong = apart()
    locked, top = sum(r["after"] > 0.01 for r in ng), max(r["after"] for r in ng)
    ok = still < 1e-3 and moving < 0.02 * top and not wrong and 0 < locked < len(cases)      # 正在翻的那一刻，两边的时间步长不一样，会差一点
    print(f"  {'ok  ' if ok else '不对'}  {len(cases)} 组（其中 {locked} 组锁住）：停稳以后和 ngspice 最多差 {still * 1000:.2f} µA，正在翻的时候最多差 {moving:.2f} mA（锁住的电流是 {top:.0f} mA）")
    bad = not ok
    for say, kw in (("NPN 的放大倍数改成 0.5", {"bn": 0.5}), ("PNP 的放大倍数改成 2", {"bp": 2.0})):
        w, _, n = apart(**kw)
        seen = w > 0.1
        bad += not seen
        print(f"  {'ok  ' if seen else '不对'}  故意把 {say}：差 {w:.1f} mA，{n} 组的结论反了，{'看得出来' if seen else '没有看出来'}")
    none = trigger(2, bn=0.5)
    bad += none is not None
    print(f"  {'ok  ' if none is None else '不对'}  两只管子放大倍数的乘积小于 1（0.5 × 1.1），灌 1 A 也锁不住")
    print("FAIL  latch" if bad else "PASS  latch：自己的求解器和 ngspice 一致")
    return 1 if bad else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="?", default="table", choices=("table", "map", "beta", "gain", "check"))
    for name, default in (("dist", None), ("inj", 1.0), ("vio", 3.3), ("long", 100.0), ("temp", 27.0)):
        ap.add_argument(f"--{name}", type=float, default=default)
    a = ap.parse_args()
    sys.exit(table([a.dist] if a.dist else [2, 5, 10, 20, 40], a) if a.what == "table" else {"map": mapping, "beta": beta, "gain": gain, "check": check}[a.what]())
