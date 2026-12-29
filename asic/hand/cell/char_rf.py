"""寄存器堆单元的特征化：读、写、直通、建立保持、最窄的写脉冲。量法和 char.py 一样，不同的是每次量之前要先把四个字写好。

每次仿真的剧本（时间单位 ns，T 是要量的那个沿）：
    读      先往第 k 个字写 b，往别的字写反的；让别的字占着位线；T 时换成第 k 个字
    写      第 k 个字里是反的，读口开着；数据先换成 b；T 时 W 升起来
    直通    W 和读口都开着，T 时数据变
"""
from __future__ import annotations

from char import LOADS, SLEWS, Bench, edge, many, pwl

PORT = {"ZA": ("RA", "RAN", 1), "ZB": ("RB", "RBN", 0)}           # 输出：选择、选择的反、反不反相
QUICK = 0.06                                                    # 准备动作用的斜坡，ns


def script(b: Bench, k: int, words: int, port: str, bit: int, kind: str, slew: float, T: float, width: float = 9.0, data: tuple | None = None) -> dict[str, str]:
    """各个输入的电压源。data：(离 T 多久 ns, 斜率 ns, 变成几)，给建立、保持时间用。"""
    v, r, q = b.vdd, slew / 0.6, QUICK
    j = k ^ 1                                                   # 先占着位线的那个字
    w = {i: [] for i in range(words)}
    d: list[tuple] = []
    ra = {i: [] for i in range(words)}
    if kind == "read":
        d += [(0.3, q, bit), (2.0, q, 1 - bit)]
        w[k] += [(0.6, q, 1), (1.6, q, 0)]
        for i in range(words):
            if i != k:
                w[i] += [(2.4, q, 1), (3.4, q, 0)]
        ra[j] += [(3.6, q, 1), (T, r, 0)]
        ra[k] += [(T, r, 1)]
    else:
        d += [(0.3, q, 1 - bit)]
        for i in range(words):
            w[i] += [(0.6, q, 1), (1.6, q, 0)]
        ra[k] += [(2.0, q, 1)]
        if kind == "write":
            d += [(3.0, q, bit)] if data is None else [(T + data[0], data[1] / 0.6, data[2])]
            w[k] += [(T, r, 1), (T + width, r, 0)]
        elif kind == "through":
            w[k] += [(2.6, q, 1)]
            d += [(T, r, bit)]
        elif kind == "close":                                   # W 在 T 时关上，数据在它附近变
            w[k] += [(2.6, q, 1), (T, r, 0)]
            d += [(T + t, s / 0.6, to) for t, s, to in data]
    sel, seln, _ = PORT[port]
    other = "RB" if sel == "RA" else "RA"
    out = {"D": pwl(v, 0, *d), "DN": pwl(v, 1, *[(t, s, 1 - to) for t, s, to in d])}
    for i in range(words):
        out |= {f"W{i}": pwl(v, 0, *w[i]), f"{sel}{i}": pwl(v, 0, *ra[i]), f"{seln}{i}": pwl(v, 1, *[(t, s, 1 - to) for t, s, to in ra[i]]), f"{other}{i}": "0", f"{other}N{i}": f"{v:g}"}
    return out


def one_edge(b: Bench, words: int, k: int, port: str, bit: int, kind: str, slew: float, load: float) -> tuple[float, float, float]:
    slow = {"tt": 1.0, "ff": 0.8}.get(b.corner, 2.6)
    T = 4.2 + slew / 0.6 + 1.0 * slow
    end = T + slew / 0.6 + slow * (1.2 + 0.055 * load)
    sel, _, inv = PORT[port]
    up = bool(bit) != bool(inv)
    inp, rising = {"read": (f"{sel}{k}", True), "write": (f"W{k}", True), "through": ("D", bool(bit))}[kind]
    d, s, e = edge(b, f"{b.cell}_{b.corner}_{kind}_{k}{port}{bit}_{slew}_{load}", script(b, k, words, port, bit, kind, slew, T), {"ZA": load, "ZB": load if port == "ZB" else 5.0} | ({"ZA": load} if port == "ZA" else {"ZA": 5.0}),
                   inp, port, rising, up, slew, T, end)
    return d, s, e - 0.5 * load * b.vdd ** 2


def arcs(b: Bench, words: int, kinds=("read", "write", "through"), slews=SLEWS, loads=LOADS) -> list[dict]:
    jobs = [(kind, k, port, bit, s, c) for kind in kinds for k in range(words) for port in PORT for bit in (0, 1) for s in slews for c in loads]
    got = dict(zip(jobs, many(lambda j: one_edge(b, words, j[1], j[2], j[3], j[0], j[4], j[5]), jobs)))
    out = []

    def table(kind, ks, port, bit):
        t = {"delay": [], "slew": [], "energy": []}
        for s in slews:
            rows = [[got[(kind, k, port, bit, s, c)] for k in ks] for c in loads]
            for n, name in enumerate(("delay", "slew")):
                t[name].append([max(x[n] for x in r) for r in rows])
            t["energy"].append([sum(x[2] for x in r) / len(r) for r in rows])
        return t
    for port, (sel, seln, inv) in PORT.items():
        edges = lambda kind, ks: {("rise" if bool(bit) != bool(inv) else "fall"): table(kind, ks, port, bit) for bit in (0, 1)}
        for k in range(words):
            if "read" in kinds:
                e = edges("read", [k])
                out += [{"out": port, "in": f"{sel}{k}", "type": "three_state_enable", "sense": "positive_unate", **e}, {"out": port, "in": f"{seln}{k}", "type": "three_state_enable", "sense": "negative_unate", **e}]
            if "write" in kinds:
                out.append({"out": port, "in": f"W{k}", "type": "rising_edge", "sense": "non_unate", **edges("write", [k])})
        if "through" in kinds:
            e = edges("through", range(words))
            out += [{"out": port, "in": "D", "type": "combinational", "sense": "negative_unate" if inv else "positive_unate", **e}, {"out": port, "in": "DN", "type": "combinational", "sense": "positive_unate" if inv else "negative_unate", **e}]
    return out


def flip(b: Bench, words: int) -> float:
    """写一次、把存着的值翻过来，单元自己花的能量（fJ）。两个读口都关着。"""
    from sim import run
    v, slow = b.vdd, 1.0 if b.corner in ("tt", "ff") else 2.6

    def one(job):
        k, bit = job
        T = 4.2 + slow
        drive = script(b, k, words, "ZB", bit, "write", 0.06, T)
        drive |= {p: "0" for p in drive if p.startswith(("RA", "RB")) and "N" not in p} | {p: f"{v:g}" for p in drive if p.startswith(("RAN", "RBN"))}
        r = run(f"{b.cell}_{b.corner}_flip_{k}{bit}", b.lines(drive, {"ZA": "3f", "ZB": "3f"}), ["tran 0.005n %.3fn" % (T + 3 * slow), f"meas tran q integ i(vcell) from={T - 0.1:.4f}n to={T + 3 * slow:.4f}n"], b.corner)
        return -1e15 * r["q"] * v
    got = many(one, [(k, bit) for k in range(words) for bit in (0, 1)])
    return sum(got) / len(got)


def closes(b: Bench, words: int, k: int, bit: int, kind: str, s_w: float, s_d: float, at: float) -> bool:
    """W 关上以后，存进去的是不是 bit。setup：数据在 T + at 才变成 bit；hold：数据早就是 bit，在 T + at 又变走。"""
    T = 6.0 + (s_w + s_d) / 0.6
    steps = [(at, s_d, bit)] if kind == "setup" else [(-3.0 - s_d, 0.036, bit), (at, s_d, 1 - bit)]
    drive = script(b, k, words, "ZB", bit, "close", s_w, T, data=steps)
    from sim import run
    end = T + (s_w + s_d) / 0.6 + (3.0 if b.corner in ("tt", "ff") else 7.0)
    v = b.vdd
    r = run(f"{b.cell}_{b.corner}_{kind}_{k}{bit}_{s_w}_{s_d}", b.lines(drive, {"ZA": "3f", "ZB": "3f"}), [f"tran 0.008n {end:.3f}n", f"meas tran z find v(n_zb) at={end - 0.05:.3f}n"], b.corner)
    return r["z"] > 0.9 * v if bit else r["z"] < 0.1 * v


def checks(b: Bench, words: int, slews=(0.02, 0.3, 1.2)) -> list[dict]:
    """建立、保持时间（ps），对 W 的下降沿。四个字里取最难的，再加 10 ps 的余量。"""
    def find(job):
        kind, bit, sw, sd = job
        worst = -1e9
        for k in range(words):
            lo, hi = (-2.5, 1.5) if kind == "setup" else (-2.5, 1.5)
            good = (lambda x: closes(b, words, k, bit, kind, sw, sd, x))
            while hi - lo > 0.004:                               # setup：越早越好；hold：越晚越好
                mid = (lo + hi) / 2
                ok = good(mid)
                if kind == "setup":
                    lo, hi = (mid, hi) if ok else (lo, mid)
                else:
                    lo, hi = (lo, mid) if ok else (mid, hi)
            worst = max(worst, -1000 * lo if kind == "setup" else 1000 * hi)
        return worst + 10
    jobs = [(kind, bit, sw, sd) for kind in ("setup", "hold") for bit in (1, 0) for sw in slews for sd in slews]
    got = dict(zip(jobs, many(find, jobs)))
    out = []
    for kind in ("setup", "hold"):
        t = {("rise" if bit else "fall"): [[got[(kind, bit, sw, sd)] for sd in slews] for sw in slews] for bit in (1, 0)}
        for k in range(words):
            out += [{"pin": "D", "clock": f"W{k}", "type": f"{kind}_falling", "slews": list(slews), **t}, {"pin": "DN", "clock": f"W{k}", "type": f"{kind}_falling", "slews": list(slews), "rise": t["fall"], "fall": t["rise"]}]
    return out


def narrow(b: Bench, words: int, slew: float = 0.06) -> float:
    """最窄的写脉冲（ps，50% 到 50%），四个字、写 0 写 1 里最难的。"""
    from sim import run
    v = b.vdd

    def ok(k, bit, w):
        T = 6.0
        drive = script(b, k, words, "ZB", bit, "write", slew, T, width=w)
        end = T + w + (3.0 if b.corner in ("tt", "ff") else 7.0)
        r = run(f"{b.cell}_{b.corner}_narrow_{k}{bit}", b.lines(drive, {"ZA": "3f", "ZB": "3f"}), [f"tran 0.008n {end:.3f}n", f"meas tran z find v(n_zb) at={end - 0.05:.3f}n"], b.corner)
        return r["z"] > 0.9 * v if bit else r["z"] < 0.1 * v

    def find(job):
        lo, hi = slew / 0.6, 2.0
        if ok(*job, lo):
            return lo
        while hi - lo > 0.003:
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if ok(*job, mid) else (mid, hi)
        return hi
    return 1000 * max(many(find, [(k, bit) for k in range(words) for bit in (0, 1)]))


def bitline(b: Bench, inputs: list[str]) -> dict[str, float]:
    """没有选中的时候，这个单元给位线添多少电容（fF）。"""
    from sim import run
    v, out = b.vdd, {}
    for z in PORT:
        drive = {p: (f"{v:g}" if p.startswith(("RAN", "RBN")) or p == "DN" else "0") for p in inputs}
        r = run(f"{b.cell}_{b.corner}_{z}", b.lines({**drive, z: pwl(v, 0, (1.0, 0.1, 1), (3.0, 0.1, 0))}, {q: "3f" for q in PORT if q != z}),
                ["tran 0.01n 4n", f"meas tran u integ i(v_{z.lower()}) from=0.9n to=1.9n", f"meas tran d integ i(v_{z.lower()}) from=2.9n to=3.9n"], b.corner)
        out[z] = 1e15 * (r["d"] - r["u"]) / 2 / v
    return out


def characterise(cell: str, pins: dict, corner: str = "tt", words: int = 4, slews=SLEWS, loads=LOADS) -> dict:
    b = Bench(cell, corner)
    ins = [p for p, w in pins.items() if w == "in"]
    idle = {p: int(p.startswith(("RAN", "RBN")) or p == "DN") for p in ins}

    def cap(p):
        from sim import run
        drive = {q: f"{x * b.vdd:g}" for q, x in idle.items() if q != p}
        r = run(f"{cell}_{corner}_cap_{p}", b.lines({**drive, p: pwl(b.vdd, 0, (1.0, 0.1, 1), (3.0, 0.1, 0))}, {q: "5f" for q in PORT}),
                ["tran 0.01n 4n", f"meas tran u integ i(v_{p.lower()}) from=0.9n to=1.9n", f"meas tran d integ i(v_{p.lower()}) from=2.9n to=3.9n"], corner)
        return 1e15 * (r["d"] - r["u"]) / 2 / b.vdd
    c = dict(zip(ins, many(cap, ins)))
    e, lines = flip(b, words), arcs(b, words, slews=slews, loads=loads)
    for a in lines:                                             # 翻存储的那一份记在 W 脚上，从“写进去又读出来”的弧里扣掉，免得算两遍
        if a["type"] == "rising_edge" or a["in"] in ("D", "DN"):
            for n in ("rise", "fall"):
                a[n]["energy"] = [[x - e for x in row] for row in a[n]["energy"]]
    return {"flip": e, "cell": cell, "corner": corner, "slews": slews, "loads": loads, "cap": c, "ocap": bitline(b, ins), "arcs": lines, "checks": checks(b, words),
            "narrow": {f"W{k}": x for x in [narrow(b, words)] for k in range(words)}, "leak": hold_leak(b, idle), "words": words}


def hold_leak(b: Bench, idle: dict[str, int]) -> float:
    """保持状态的漏电（nW）：四个字写好以后停住，量电源电流。"""
    from sim import run
    v = b.vdd
    drive = {p: f"{x * v:g}" for p, x in idle.items()} | {f"W{k}": pwl(v, 0, (0.6, 0.06, 1), (1.6, 0.06, 0)) for k in range(4)}
    r = run(f"{b.cell}_{b.corner}_leak", b.lines(drive, {q: "3f" for q in PORT}), ["option gmin=1e-15 abstol=1e-15 reltol=1e-4", "tran 1n 4000n", "meas tran q avg i(vcell) from=3000n to=4000n"], b.corner)
    return -1e9 * r["q"] * v
