#!/usr/bin/env python3
"""检查这一章的练习：python3 grader.py 练习 ex|sol

    stick     写一行棍棒图：选择信号从外面来的反相二选一，6 格以内，布得通
    mend      一个画坏了的与非门，改矩形，改到规则合格、连线正确
    edge      从波形里量延迟和转换时间
    ripple    用输出反相的全加器搭 16 位加法器，进位路上一个反相器也不许有
只用标准库；stick 要一个 C++ 编译器，ripple 要 Yosys。
"""
from __future__ import annotations

import importlib.util
import json
import math
import random
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import rules  # noqa: E402
import switch  # noqa: E402
from stick import Cell  # noqa: E402


def fail(why: str) -> int:
    print(f"FAIL  {why}")
    return 1


# ───────────── stick ─────────────
WIDE = 6


def stick(where: str) -> int:
    f = HERE / where / "stick.txt"
    text = " ".join(x for x in f.read_text(encoding="utf-8").split("\n") if x.strip() and not x.startswith("#")).strip()
    if not text:
        return fail(f"{f.relative_to(HERE)} 里还没有写棍棒图")
    ins = ["a", "b", "s", "sn"]
    try:
        c = Cell("ex_stick", text, {**{p: "in" for p in ins}, "y": "out"}, 0.42, 0.64)
    except (ValueError, IndexError) as e:
        return fail(f"棍棒图读不下去：{e}")
    extra = {d["g"] for d in c.devices} - set(ins) - {n for d in c.devices for n in (d["d"], d["s"])}
    if extra:
        return fail(f"栅极接到了没有的信号：{'、'.join(sorted(extra))}。只有 a、b、s、sn 四个输入")
    for bits, y in switch.truth(c.devices, ins, ["y"]):
        (a, b, s, sn), got = bits, y["y"]
        if s != sn and got != 1 - (b if s else a):
            return fail(f"a={a} b={b} s={s} sn={sn}：y 应当是 {1 - (b if s else a)}，你的是{ {'z': '悬空', 'x': '短路'}.get(got, f' {got}')}")
    if c.sites > WIDE:
        return fail(f"功能对了，最窄也要 {c.least / 460:.2f} 格，限 {WIDE} 格")
    left = []
    for seed in range(1, 25):
        c = Cell("ex_stick", text, {**{p: "in" for p in ins}, "y": "out"}, 0.42, 0.64, sites=WIDE, seed=seed, iters=120, press=((1.25, 1.0), (1.08, 0.4))[seed % 2])
        if c.route() and not rules.check(c):
            print(f"PASS  stick：{len(c.devices)} 只晶体管，{c.sites} 格，第 {seed} 个种子布通，规则合格。库里的 mux2i_1 自带反相器，要 8 格")
            return 0
        left.append(c.left)
    return fail(f"功能对了，宽度也够，可是 24 个种子都没有布通，最少还撞 {min(left)} 处：把单元里空着的地方用 >0.02 这样的写法挪到挤的地方去")


# ───────────── mend ─────────────
NAND2 = dict(pins={"A": "in", "B": "in", "Y": "out"}, wn=0.65, wp=1.0)


def mend(where: str) -> int:
    import cells
    text = (HERE / where / "mend.txt").read_text(encoding="utf-8")
    try:
        c = cells.read(text, "ex_mend", NAND2)
    except (ValueError, IndexError, StopIteration) as e:
        return fail(f"文件读不下去：{e!r}")
    if c.stick != cells.read((HERE / "layouts/hand__nand2_1.txt").read_text(encoding="utf-8"), "ref", NAND2).stick or c.sites != 3:
        return fail("只改矩形，stick 和 size 两行不要动")
    bad = rules.check(c)
    if bad:
        return fail(f"还有 {len(bad)} 处：\n      " + "\n      ".join(bad[:8]))
    print(f"PASS  mend：{len(c.wires)} 个矩形，规则合格，三根信号线各自连成一片，没有短路")
    return 0


# ───────────── edge ─────────────
def edge(where: str) -> int:
    spec = importlib.util.spec_from_file_location("ex_edge", HERE / where / "edge.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    rnd = random.Random(4)
    cases = []
    for k in range(60):
        vdd = rnd.choice((1.8, 1.6, 1.95))
        rise_in, rise_out = rnd.random() < 0.5, rnd.random() < 0.5
        t0, ramp = rnd.uniform(1.0, 2.0), rnd.uniform(0.03, 0.8)
        d, tau = rnd.uniform(0.05, 0.6), rnd.uniform(0.02, 0.3)
        early = k % 3 == 0                                        # 输出先抖一下（没有过一半），再真正翻过去
        late = k % 4 == 1                                         # 在 t0 之前还翻过一次：准备动作，不能算进去
        t, a, y = [], [], []
        x = 0.0
        while x < 6.0:
            u = min(1.0, max(0.0, (x - t0) / ramp))
            a.append(vdd * (u if rise_in else 1 - u))
            w = 1 / (1 + math.exp(-(x - t0 - d) / tau * 2.0)) if x > t0 - 0.6 else 0.0
            if early and t0 - 0.5 < x < t0 - 0.3:
                w += 0.25
            if late and x < 0.5:
                w = 1.0 if x < 0.25 else max(0.0, 1.0 - (x - 0.25) * 8)
            y.append(vdd * (w if rise_out else 1 - w))
            t.append(x)
            x += rnd.uniform(0.004, 0.03)
        cases.append((t, a, y, vdd, t0))

    def cross(t, v, level, after, last=False):
        hit = None
        for i in range(1, len(t)):
            if t[i] >= after and (v[i - 1] - level) * (v[i] - level) <= 0 and v[i] != v[i - 1]:
                hit = t[i - 1] + (level - v[i - 1]) / (v[i] - v[i - 1]) * (t[i] - t[i - 1])
                if not last:
                    return hit
        return hit
    for k, (t, a, y, vdd, t0) in enumerate(cases):
        want = 1000 * (cross(t, y, vdd / 2, t0 - 0.6) - cross(t, a, vdd / 2, t0)), 1000 * abs(cross(t, y, 0.8 * vdd, t0 - 0.2) - cross(t, y, 0.2 * vdd, t0 - 0.2))
        try:
            got = m.measure(list(t), list(a), list(y), vdd, t0)
            got = float(got[0]), float(got[1])
        except Exception as e:                                                # noqa: BLE001
            return fail(f"你的函数自己出错了：{e!r}")
        for name, g, w in zip(("延迟", "转换时间"), got, want):
            if not abs(g - w) < 0.5:
                return fail(f"第 {k + 1} 份波形（电源 {vdd} V，输入从 {t0:.2f} ns 开始变）：{name}应当是 {w:.1f} ps，你量出来 {g:.1f} ps")
    print(f"PASS  edge：{len(cases)} 份波形，延迟和转换时间都在 0.5 ps 以内")
    return 0


# ───────────── ripple ─────────────
N, INVERTERS = 16, 24


def ripple(where: str) -> int:
    d = HERE / "build" / f"ripple_{where}"
    d.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ROOT / "tools"))
    from env import tool_env
    src = HERE / where / "ripple.sv"
    ys = f"read_verilog -sv {src}; hierarchy -top ripple16 -check; proc; flatten; opt_clean; simplemap; opt_clean -purge; write_json net.json"
    r = subprocess.run(["yosys", "-Q", "-q", "-p", ys], cwd=d, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if r.returncode:
        return fail("Yosys 读不下去：" + (r.stderr + r.stdout).strip()[-500:])
    top = json.loads((d / "net.json").read_text(encoding="utf-8"))["modules"]["ripple16"]
    cells = {k: (c["type"], {p: b[0] for p, b in c["connections"].items()}) for k, c in top["cells"].items()}
    odd = sorted({t for t, _ in cells.values()} - {"hand__fan_1", "$_NOT_"})
    if odd:
        return fail(f"只许用 hand__fan_1 和反相器（~），你还用了 {'、'.join(odd)}")
    many = {t: sum(x == t for x, _ in cells.values()) for t in ("hand__fan_1", "$_NOT_")}
    rnd, vec = random.Random(8), 600
    val, depth = {"0": 0, "1": (1 << vec) - 1, "x": 0}, {}
    ins = {p: [rnd.getrandbits(vec) for _ in top["ports"][p]["bits"]] for p in ("a", "b", "ci")}
    for k in range(40):                                              # 几十组让进位一直传到头
        for i in range(N):
            x = rnd.getrandbits(1)
            ins["a"][i] = ins["a"][i] & ~(1 << k) | x << k
            ins["b"][i] = ins["b"][i] & ~(1 << k) | (1 - x) << k
    for p, v in ins.items():
        for b, x in zip(top["ports"][p]["bits"], v):
            val[b], depth[b] = x, 0 if p == "ci" else None            # depth：从 ci 到这里经过几个单元；None 表示和 ci 无关
    todo, full = dict(cells), (1 << vec) - 1
    while todo:
        go = [k for k, (t, c) in todo.items() if all(c[p] in val for p in (("A",) if t == "$_NOT_" else ("A", "B", "CI")))]
        if not go:
            return fail("电路里有环，或者有的输入没有接")
        for k in go:
            t, c = todo.pop(k)
            far = [depth.get(c[p]) for p in (("A",) if t == "$_NOT_" else ("A", "B", "CI"))]
            far = None if all(x is None for x in far) else 1 + max(x for x in far if x is not None)
            if t == "$_NOT_":
                val[c["Y"]], depth[c["Y"]] = full & ~val[c["A"]], far
            else:
                a, b, ci = val[c["A"]], val[c["B"]], val[c["CI"]]
                for p, x in (("CON", a & b | ci & (a | b)), ("SN", a ^ b ^ ci)):
                    if p in c:
                        val[c[p]], depth[c[p]] = full & ~x, far
    for k in range(vec):
        g = lambda p: sum((val[b] >> k & 1) << i for i, b in enumerate(top["ports"][p]["bits"]))
        a, b, ci = g("a"), g("b"), g("ci")
        if g("s") + (g("co") << N) != a + b + ci:
            return fail(f"{a} + {b} + {ci} 应当是 {a + b + ci}，你的加法器说 s = {g('s')}，co = {g('co')}")
    if many["hand__fan_1"] != N:
        return fail(f"结果对，可是用了 {many['hand__fan_1']} 个全加器，{N} 位只要 {N} 个")
    deep = depth[top["ports"]["co"]["bits"][0]]
    if deep != N:
        return fail(f"结果对，从 ci 到 co 要过 {deep} 个单元，应当只过 {N} 个全加器：进位路上还有反相器（一共用了 {many['$_NOT_']} 个）")
    if many["$_NOT_"] > INVERTERS:
        return fail(f"结果对，进位路上也没有反相器了，可是一共用了 {many['$_NOT_']} 个反相器，限 {INVERTERS} 个")
    print(f"PASS  ripple：{N} 个全加器，{many['$_NOT_']} 个反相器，都不在进位路上；{vec} 组加数全对")
    return 0


if __name__ == "__main__":
    name, where = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "ex"
    sys.exit({"stick": stick, "mend": mend, "edge": edge, "ripple": ripple}[name](where))
