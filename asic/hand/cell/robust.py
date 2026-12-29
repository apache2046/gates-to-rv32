#!/usr/bin/env python3
"""存储单元经不经得起折腾。全部用提取出来的版图，在 ngspice 里跑。

    python3 robust.py read       两个口同时读同一个字，位线上还留着相反的值，或者被别人死死按在相反的值上：存着的那一位会不会翻
    python3 robust.py line       位线：没选中的字漏多少电；四个字一起选中会怎样
    python3 robust.py overlap    换字的那一刻，位线没有人驱动、或者被两个字同时驱动：电流多大，存储晃多少
    python3 robust.py write      写：写脉冲最窄多窄，数据线的低电平最高多高还写得进去
    python3 robust.py mc [N]     每只管子带随机失配，N 份单元（每份 8 个样本）：写要多久，读的时候晃多少
    python3 robust.py margin [N] 写最难的那个条件下，N 份带失配的单元，余量各剩多少；真的驱动能把数据线拉到多低
    --quick                      只跑几种条件，看程序通不通

条件：五个工艺角，电源从库里最低的 1.28 V 到最高的 1.95 V，温度 -40、25、100 ℃。
失配用代工厂原来的分档模型：0.42/0.15 的 N 管，阈值的标准差 24 mV。另一套连续的模型是它的两倍。测试片上八对管子量出来是 15 mV，样本太少，
95% 的把握在 10 和 29 之间，所以只能说这里多半偏严。
"""
from __future__ import annotations

import math
import re
import sys

from char import Bench, many, pwl
from sim import run

CELL, WORDS = "hand__rf4r2_1", 4
PROCESS, VOLTS, TEMPS = ("tt", "ss", "ff", "sf", "fs"), (1.28, 1.6, 1.8, 1.95), (-40, 25, 100)
QUICK = "--quick" in sys.argv
Q = 0.06


def conditions() -> list[tuple]:
    if QUICK:
        return [("tt", 1.8, 25), ("fs", 1.28, -40)]
    return [(p, v, t) for p in PROCESS for v in VOLTS for t in TEMPS]


def storage(b: Bench) -> dict[int, tuple[str, str]]:
    """第 k 个字的两个存储节点在提取网表里叫什么：（和 D 同相的, 反相的）。照写入管找：栅极是 Wk，一头是 D 或 DN。"""
    out: dict[int, list] = {k: [None, None] for k in range(WORDS)}
    for d, g, s in re.findall(r"^X\d+ (\S+) (\S+) (\S+) VNB", b.text, re.M):
        m = re.fullmatch(r"W(\d)", g)
        if m:
            wire, node = (d, s) if d in ("D", "DN") else (s, d)
            out[int(m[1])][wire == "DN"] = node
    return {k: tuple(v) for k, v in out.items()}


def bench(v: float) -> Bench:
    b = Bench(CELL)
    b.vdd = v
    return b


def sources(b: Bench, w: dict, d: list, ra: dict, rb: dict | None = None, skew: float = 0.0) -> dict[str, str]:
    """w、ra、rb：{第几个字: [(时刻, 斜坡, 0/1), …]}；d：数据。skew：选择的反相那一根比正相的晚多少 ns。"""
    v, rb = b.vdd, ra if rb is None else rb
    out = {"D": pwl(v, 0, *d), "DN": pwl(v, 1, *[(t, r, 1 - x) for t, r, x in d])}
    for k in range(WORDS):
        out[f"W{k}"] = pwl(v, 0, *w.get(k, []))
        for p, s in (("RA", ra), ("RB", rb)):
            out[f"{p}{k}"] = pwl(v, 0, *s.get(k, []))
            out[f"{p}N{k}"] = pwl(v, 1, *[(t + skew, r, 1 - x) for t, r, x in s.get(k, [])])
    return out


def fill(bits: list[int], t: float = 0.5, step: float = 3.0) -> tuple[dict, list, float]:
    """把四个字写成 bits。→（W 的动作, D 的动作, 写完的时刻）"""
    w, d = {}, []
    for k, x in enumerate(bits):
        d.append((t, Q, x))
        w[k] = [(t + 0.8, Q, 1), (t + 2.2, Q, 0)]
        t += step
    return w, d, t


def swing(name: str, node: str, a: float, z: float) -> list[str]:
    return [f"meas tran {name}hi max v(x1.{node.lower()}) from={a:.3f}n to={z:.3f}n", f"meas tran {name}lo min v(x1.{node.lower()}) from={a:.3f}n to={z:.3f}n", f"meas tran {name}end find v(x1.{node.lower()}) at={z - 0.05:.3f}n"]


def off(r, name: str, bit: int, v: float) -> tuple[float, bool]:
    """存储节点离它该在的电平最远多少（占电源的几成），最后还对不对。"""
    far = (v - r[name + "lo"]) / v if bit else r[name + "hi"] / v
    return far, (r[name + "end"] > 0.9 * v) if bit else (r[name + "end"] < 0.1 * v)


# ───────────── 读 ─────────────
def read() -> int:
    bad, worst = 0, {}

    def one(job):
        (p, v, t), k, bit, force = job
        b = bench(v)
        s = storage(b)[k]
        bits = [1 - bit] * WORDS
        bits[k] = bit
        w, d, T = fill(bits)
        T += 1.0
        ra = {k ^ 1: [(T - 0.8, Q, 1), (T + 6, 0.03, 0)], k: [(T + 6, 0.03, 1)]}                 # 先读相反的字，把两根位线带到相反的值，再两个口一起换过来
        lines = b.lines(sources(b, w, d, ra), {"ZA": "60f", "ZB": "60f"})
        if force:                                                                                  # 从外面把位线按在相反的值上：经过 100 欧
            lines += [f"vfa fa 0 {0 if bit == 0 else v}", f"vfb fb 0 {v if bit == 0 else 0}", "rfa n_za fa 100", "rfb n_zb fb 100"]
        r = run(f"rob_read_{p}_{v}_{t}_{k}{bit}{int(force)}", lines, [f"tran 0.01n {T + 20:.2f}n", *swing("m", s[0], T + 5.9, T + 20), *swing("q", s[1], T + 5.9, T + 20)], p, vdd=v, temp=t)
        a, ok1 = off(r, "m", bit, v)
        c, ok2 = off(r, "q", 1 - bit, v)
        return max(a, c), ok1 and ok2
    jobs = [(c, k, bit, force) for c in conditions() for k in range(WORDS) for bit in (0, 1) for force in (False, True)]
    for job, (far, ok) in zip(jobs, many(one, jobs)):
        bad += not ok
        key = (job[0][0], job[3])
        worst[key] = max(worst.get(key, (0,)), (far, *job[0][1:], job[1], job[2]))
    print("两个口同时读一个字，两根位线（各 60 fF）上原来是相反的值。存储节点离开自己的电平最远多少，占电源的几成")
    for p in dict.fromkeys(c[0] for c in conditions()):
        print(f"  {p}  " + "    ".join(f"{'位线从外面按住' if f else '位线自己放电　'} {100 * worst[p, f][0]:4.1f}%（{worst[p, f][1]} V，{worst[p, f][2]} ℃）" for f in (False, True)))
    print(f"{'PASS' if not bad else 'FAIL'}  {len(jobs)} 次读，{bad} 次把存着的值弄丢了")
    return bad


# ───────────── 位线 ─────────────
def line() -> int:
    bad, rows = 0, []

    def one(job):
        (p, v, t), what = job
        b = bench(v)
        s = storage(b)
        bits = [1, 0, 0, 0] if what in ("one", "leak1") else [0, 1, 1, 1] if what in ("zero", "leak0") else [1, 0, 1, 0]
        w, d, T = fill(bits)
        sel = {0: [(T, Q, 1)]} if what in ("one", "zero") else {k: [(T, Q, 1)] for k in range(WORDS)} if what == "all" else {}
        if what.startswith("leak"):                                                                # 谁也不选，外面有人把位线拉住：没选中的四个字漏多少
            extra = [f"vza n_za 0 {v if what == 'leak1' else 0}", f"vzb n_zb 0 {v if what == 'leak1' else 0}"]
        else:
            extra = []
        lines = b.lines(sources(b, w, d, sel), {"ZA": "20f", "ZB": "20f"}) + extra
        end = T + 200
        ctl = ["option gmin=1e-15 abstol=1e-15 reltol=1e-4", f"tran 0.1n {end:.1f}n", f"meas tran za avg v(n_za) from={end - 50:.1f}n to={end}n", f"meas tran zb avg v(n_zb) from={end - 50:.1f}n to={end}n", f"meas tran i avg i(vcell) from={end - 50:.1f}n to={end}n"]
        ctl += [f"meas tran ia avg i(vza) from={end - 50:.1f}n to={end}n", f"meas tran ib avg i(vzb) from={end - 50:.1f}n to={end}n"] if extra else []
        for k in range(WORDS):
            ctl += swing(f"m{k}", s[k][0], T, end)
        r = run(f"rob_line_{p}_{v}_{t}_{what}", lines, ctl, p, vdd=v, temp=t)
        kept = all(off(r, f"m{k}", bits[k], v)[1] for k in range(WORDS))
        return r, kept
    jobs = [(c, what) for c in conditions() for what in ("one", "zero", "leak1", "leak0", "all")]
    got = dict(zip(jobs, many(one, jobs)))
    bad = sum(not kept for _, kept in got.values())
    for p in dict.fromkeys(c[0] for c in conditions()):
        cs = [c for c in conditions() if c[0] == p]
        err = max((abs(r["za"] - (0 if what == "one" else c[1])), c) for c in cs for what in ("one", "zero") for r in [got[c, what][0]])
        lk = max((max(abs(got[c, w][0][x]) for w in ("leak1", "leak0") for x in ("ia", "ib")), c) for c in cs)
        al = max((abs(got[c, "all"][0]["i"]), c) for c in cs)
        rows.append(f"  {p}{1e6 * err[0]:>18.2f}{1e12 * lk[0]:>18.1f}（{lk[1][1]:.2f} V，{lk[1][2]} ℃）{1e6 * al[0]:>11.0f}（{al[1][1]:.2f} V，{al[1][2]} ℃）")
    print("每个工艺角里最坏的。只选一个字、其余三个存着相反的值：位线离电源或地多远；一个也不选：一根位线漏多少")
    print("       只选一个，离轨 µV    都不选，漏电 pA          四个都选中，电源 µA")
    print("\n".join(rows))
    print(f"{'PASS' if not bad else 'FAIL'}  {len(jobs)} 种情形，{bad} 种丢了存着的值（四个字一起选中也算在里面）")
    return bad


# ───────────── 换字 ─────────────
def overlap() -> int:
    bad = 0
    shifts = (-0.2, -0.1, -0.05, 0.0, 0.05, 0.1, 0.2)

    def one(job):
        (p, v, t), dt, skew, same = job
        b = bench(v)
        s = storage(b)
        bits = [1, 1 if same else 0, 0, 0]
        w, d, T = fill(bits)
        T += 2.0
        ra = {0: [(T - 1.5, Q, 1), (T, Q, 0)], 1: [(T + dt, Q, 1)]}
        r = run(f"rob_over_{p}_{v}_{t}_{dt}_{skew}_{int(same)}", b.lines(sources(b, w, d, ra, skew=skew), {"ZA": "20f", "ZB": "20f"}),
                [f"tran 0.004n {T + 4:.3f}n", f"meas tran pk min i(vcell) from={T - 0.4:.3f}n to={T + 1.5:.3f}n", f"meas tran q integ i(vcell) from={T - 0.4:.3f}n to={T + 3.9:.3f}n", *swing("a", s[0][0], T - 0.4, T + 3.9), *swing("b", s[1][0], T - 0.4, T + 3.9)], p, vdd=v, temp=t)
        a, ok1 = off(r, "a", bits[0], v)
        c, ok2 = off(r, "b", bits[1], v)
        return -1e6 * r["pk"], -1e15 * r["q"] * v, max(a, c), ok1 and ok2
    cs = [("tt", 1.8, 25)] if QUICK else [("tt", 1.8, 25), ("ff", 1.95, -40), ("ss", 1.6, 100)]
    jobs = [(c, dt, skew, same) for c in cs for skew in (0.0, 0.05) for same in (False, True) for dt in shifts]
    got = dict(zip(jobs, many(one, jobs)))
    print("两个口一起从字 0 换到字 1。提前：字 1 在字 0 放手以前就选中了（两个字同时驱动）；推后：中间一段没有人驱动。位线各 20 fF")
    for c in cs:
        for skew in (0.0, 0.05):
            for same in (False, True):
                print(f"  {c[0]} {c[1]} V {c[2]} ℃，反相的选择线晚 {1000 * skew:.0f} ps，两个字存的{'一样' if same else '相反'}")
                print("      字 1 晚多少 ps   " + "".join(f"{1000 * dt:>8.0f}" for dt in shifts))
                for k, name in enumerate(("电流最大 µA ", "能量 fJ     ", "存储晃动 %  ")):
                    print(f"      {name}     " + "".join(f"{(100 if k == 2 else 1) * got[c, dt, skew, same][k]:>8.1f}" for dt in shifts))
    bad = sum(not x[3] for x in got.values())
    print(f"{'PASS' if not bad else 'FAIL'}  {len(jobs)} 次换字，{bad} 次丢了存着的值")
    return bad


# ───────────── 写 ─────────────
def wrote(c: tuple, k: int, bit: int, width: float, low: float = 0.0, tag: str = "", more: list[str] = ()) -> bool:
    """第 k 个字从 1-bit 写成 bit。写脉冲 width ns（50% 到 50%）；低的那根数据线停在 low 伏。"""
    p, v, t = c
    b = bench(v)
    s = storage(b)[k]
    w, d, T = fill([1 - bit] * WORDS)
    T += 1.0
    w[k] = [*w[k], (T, 0.03, 1), (T + width, 0.03, 0)]
    drive = sources(b, w, [*d, (T - 0.8, Q, bit)], {})
    if low:                                                             # 数据变了以后，低的那根只能降到 low
        x = "DN" if bit else "D"
        drive[x] = re.sub(r" ([\d.]+)n 0\)$", rf" \1n {low:g})", drive[x])
    r = run(f"rob_write_{p}_{v}_{t}_{k}{bit}{tag}", b.lines(drive, {"ZA": "5f", "ZB": "5f"}) + list(more), [f"tran 0.004n {T + width + 6:.3f}n", *swing("m", s[0], T, T + width + 6)], p, vdd=v, temp=t)
    return off(r, "m", bit, v)[1]


def pulse(job, more=(), tag="") -> float:
    """最窄的写脉冲，ns。"""
    c, k, bit = job
    lo, hi = 0.03, 4.0
    if not wrote(c, k, bit, hi, 0.0, tag, more):
        return float("inf")
    while hi - lo > 0.004:
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if wrote(c, k, bit, mid, 0.0, tag, more) else (mid, hi)
    return hi


def level(job, more=(), tag="", step: float = 0.01) -> float:
    """低的那根数据线最高停在多少还写得进去，伏。"""
    c, k, bit = job
    lo, hi = 0.001, c[1]
    while hi - lo > step:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if wrote(c, k, bit, 4.0, mid, "l" + tag, more) else (lo, mid)
    return lo


def write() -> int:
    jobs = [(c, k, bit) for c in conditions() for k in ((0, 3) if not QUICK else (0,)) for bit in (0, 1)]
    a, z = dict(zip(jobs, many(pulse, jobs))), dict(zip(jobs, many(level, jobs)))
    print("最窄的写脉冲（ps，数据早就稳了），和低的那根数据线最高停在多少还写得进去（占电源的几成）")
    temps = sorted({c[2] for c in conditions()})
    print("             " + "".join(f"{f'{v} V':^19}" for v in VOLTS))
    print("℃          " + "".join("".join(f"{t:>5}" for t in temps) + "    " for _ in VOLTS))
    for p in dict.fromkeys(c[0] for c in conditions()):
        for name, tab, scale in (("脉冲", a, 1000), ("电平", z, None)):
            row = ""
            for v in VOLTS:
                for t in temps:
                    x = [tab[j] for j in jobs if j[0] == (p, v, t)]
                    row += f"{'':>5}" if not x else f"{max(x) * 1000:>5.0f}" if scale else f"{100 * min(x) / v:>4.0f}%"
                row += "    "
            print(f"  {p} {name} {row}")
    bad = sum(x == float("inf") for x in a.values())
    print(f"{'PASS' if not bad else 'FAIL'}  {len(jobs)} 种情形，{bad} 种 4 ns 的脉冲也写不进去")
    return bad


# ───────────── 失配 ─────────────
def mc(n: int) -> int:
    """每份单元先写全 0，再同时写四个 1，再同时写四个 0：八个写入时间。然后两个口带着相反的位线读，看存储晃多少。"""
    cs = [("tt", 1.8, 25), ("fs", 1.6, -40), ("fs", 1.28, -40), ("ss", 1.28, -40), ("ff", 1.95, 100)]
    total = 0

    def one(job):
        (p, v, t), seed = job
        b = bench(v)
        s = storage(b)
        w = {k: [(1.0, Q, 1), (4.0, Q, 0), (6.0, 0.03, 1), (14.0, Q, 0), (16.0, 0.03, 1), (24.0, Q, 0)] for k in range(WORDS)}
        d = [(5.0, Q, 1), (15.0, Q, 0), (25.0, Q, 1)]
        w[1], w[3] = [*w[1], (26.0, Q, 1), (29.0, Q, 0)], [*w[3], (26.0, Q, 1), (29.0, Q, 0)]              # 字 1、3 改成 1，字 0、2 留 0
        ra = {1: [(30.0, Q, 1), (36.0, 0.03, 0)], 0: [(36.0, 0.03, 1)]}
        ctl = ["tran 0.005n 42n"]
        for k in range(WORDS):
            m, q = (x.lower() for x in s[k])
            ctl += [f"meas tran u{k} find v(x1.{m}) at=13.9n", f"meas tran t{k} when v(x1.{m})={0.9 * v} cross=1 td=6n",
                    f"meas tran d{k} find v(x1.{m}) at=23.9n", f"meas tran f{k} when v(x1.{q})={0.9 * v} cross=1 td=16n"]
        ctl += swing("m", s[0][0], 35.9, 42) + swing("q", s[0][1], 35.9, 42)
        r = run(f"rob_mc_{p}_{v}_{t}_{seed}", [".param mc_mm_switch=1", f".option seed={seed}", *b.lines(sources(b, w, d, ra), {"ZA": "60f", "ZB": "60f"})], ctl, p, vdd=v, temp=t)
        times, lost = [], 0
        for k in range(WORDS):
            lost += not r[f"u{k}"] > 0.9 * v
            lost += not r[f"d{k}"] < 0.1 * v
            times += [1e12 * r[f"t{k}"] - 6000 if f"t{k}" in r else float("inf"), 1e12 * r[f"f{k}"] - 16000 if f"f{k}" in r else float("inf")]
        far = max(off(r, "m", 0, v)[0], off(r, "q", 1, v)[0])
        return times, far, lost + (not off(r, "m", 0, v)[1])
    print(f"每个条件 {n} 份单元，每份 8 种写（四个字，写 1、写 0）。写入时间：W 升过一半，到升起来的那个存储节点到 90%")
    print("下面是最慢的那一种写：平均、标准差、最慢的一份，它离平均几倍标准差；读的时候存储点最多晃多少；写错、读丢几次")
    print("                      平均 ps   标准差  最慢 ps    倍数    晃    错")
    for c in cs[:1] if QUICK else cs:
        got = many(one, [(c, seed) for seed in range(1, n + 1)])
        x = max(([g[0][k] for g in got] for k in range(2 * WORDS)), key=max)        # 八种写不是同一种东西，不混在一起算标准差
        lost = sum(g[2] for g in got)
        total += lost
        fine = [t for t in x if t < 1e6]
        mean = sum(fine) / len(fine)
        sd = math.sqrt(sum((t - mean) ** 2 for t in fine) / (len(fine) - 1))
        print(f"  {c[0]}  {c[1]:.2f} V  {c[2]:>4} ℃{mean:>11.0f}{sd:>9.1f}{max(x):>9.0f}{(max(x) - mean) / sd:>8.1f}{100 * max(g[1] for g in got):>6.1f}%{lost:>5}", flush=True)
    print(f"{'PASS' if not total else 'FAIL'}  一共出错 {total} 次")
    return total


# ───────────── 写的余量，带失配 ─────────────
WIRE = 250                                                              # 从驱动到最远的那个单元，电阻最多 226 Ω（布完线的寄存器堆里提取的），往上取整


def driven(c: tuple, bit: int, seed: int) -> tuple[bool, float]:
    """低的那根数据线不用理想的电源，换成电路里真的那种驱动：库里的 inv_4，经过一段线。→（写进去了吗, 写的时候那根线最高被顶到多少，占电源的几成）"""
    from extract import netlist
    p, v, t = c
    b = bench(v)
    s = storage(b)[0]
    w, d, T = fill([1 - bit] * WORDS)
    T += 1.0
    w[0] = [*w[0], (T, 0.03, 1), (T + 4.0, 0.03, 0)]
    drive = sources(b, w, [*d, (T - 0.8, Q, bit)], {})
    low, high = ("DN", "D") if bit else ("D", "DN")
    text, ports = netlist("inv_4")
    pin = {"VPWR": "vdrv", "VPB": "vdrv", "VGND": "0", "VNB": "0", "A": "drv_in", "Y": "drv_out"}
    del drive[low]
    lines = b.lines(drive, {"ZA": "5f", "ZB": "5f"}) + [text, "vdrv vdrv 0 {vdd}", f"xdrv {' '.join(pin[x] for x in ports)} {re.search(r'^.subckt (?P<n>[^ ]+)', text, re.M)['n']}",
                                                        f"vdrv_in drv_in 0 {drive[high]}", f"rline drv_out n_{low.lower()} {WIRE}", f"cline n_{low.lower()} 0 30f"]
    r = run(f"rob_drive_{p}_{v}_{t}_{bit}_{seed}", lines + ([".param mc_mm_switch=1", f".option seed={seed}"] if seed else []),
            [f"tran 0.004n {T + 10:.3f}n", *swing("m", s[0], T, T + 10), f"meas tran top max v(n_{low.lower()}) from={T - 0.1:.3f}n to={T + 4:.3f}n"], p, vdd=v, temp=t)
    return off(r, "m", bit, v)[1], r["top"] / v


def margin(n: int) -> int:
    c = ("fs", 1.28, 100)
    more = lambda seed: [".param mc_mm_switch=1", f".option seed={seed}"]
    jobs = [(bit, seed) for bit in (0, 1) for seed in range(1, n + 1)]
    lv = dict(zip(jobs, many(lambda j: level((c, 0, j[0]), more(j[1]), f"m{j[1]}", 0.004) / c[1], jobs)))
    pw = dict(zip(jobs, many(lambda j: 1000 * pulse((c, 0, j[0]), more(j[1]), f"m{j[1]}"), jobs)))
    dr = dict(zip(jobs, many(lambda j: driven(c, *j), jobs)))
    print(f"{c[0]}，{c[1]} V，{c[2]} ℃：写最难的条件。{n} 份单元，每只管子带失配")
    print("                                       平均   标准差   最差的一份   一千位里最差的，按正态分布外推")
    for bit in (0, 1):
        for name, tab, sign, form in (("低电平最高停在，占电源的", lv, -1, "{:.1f}%"), ("最窄的写脉冲", pw, 1, "{:.0f} ps")):
            x = [tab[bit, s] * (100 if tab is lv else 1) for s in range(1, n + 1)]
            m = sum(x) / n
            sd = math.sqrt(sum((q - m) ** 2 for q in x) / (n - 1))
            cells = [form.format(m), form.format(sd), form.format((max if sign > 0 else min)(x)), form.format(m + sign * 3.1 * sd)]
            print(f"  写 {bit}  {name}" + " " * (26 - 2 * len(name)) + "".join(f"{q:>10}" for q in cells))
    bad = sum(not ok for ok, _ in dr.values())
    print(f"真的驱动（inv_4，经过 {WIRE} Ω 的线）：写的时候低的那根最高被顶到电源的 {100 * max(x for _, x in dr.values()):.1f}%")
    print(f"{'PASS' if not bad else 'FAIL'}  用真的驱动写 {len(jobs)} 次，{bad} 次没有写进去")
    return bad


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if not a or a[0] not in ("read", "line", "overlap", "write", "mc", "margin"):
        sys.exit(__doc__)
    sys.exit(bool({"mc": mc, "margin": margin}[a[0]](int(a[1]) if len(a) > 1 else 200) if a[0] in ("mc", "margin") else {"read": read, "line": line, "overlap": overlap, "write": write}[a[0]]()))
