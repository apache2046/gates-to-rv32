#!/usr/bin/env python3
"""赛场：四道小题，工具的成绩、书上的成绩、你的成绩排在一张榜上。只用标准库、OSS CAD Suite 和 sky130 的单元库。

    python3 arena.py                      成绩榜
    python3 arena.py ideas bcd8           这道题试过的每一种写法，工具各做到多小
    python3 arena.py bcd8 my.sv           交一份 RTL：工具用 604 种做法综合，每一档时间挑最小的，过了裁判才上榜
    python3 arena.py bcd8 my.v            交一份网表，单元都要是 sky130_fd_sc_hd 的
    python3 arena.py bcd8 my.py           交一个程序，里面有 build(limit)，返回一个 cellnet.Net；limit 是 ps，0 表示不限时间
    python3 arena.py nets                 书上的网表，裁判重新看一遍
    python3 arena.py measure              重新量一遍 rtl/ 里的全部写法，写进 data/ideas.json；再把书上的网表写成式子交给工具，写进 data/given.json

裁判不听解释，只看这几件事：每根线恰好一个驱动，单元都在库里；全部输入都对（clz32 是两万组随机，再和 rtl/clz32.sv 证明等价）；面积和延迟从头量。
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "lib"), str(HERE.parent / "structure")]
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402

RTL, NETS, MINE, DATA = HERE / "rtl", HERE / "nets", J.WORK / "llm" / "mine", HERE / "data" / "ideas.json"
GIVEN = HERE / "data" / "given.json"


def rr(v: dict) -> dict:
    for i in range(8):
        k = (v["ptr"] + i) % 8
        if v["req"] >> k & 1:
            return {"gnt": 1 << k}
    return {"gnt": 0}


# 名字：（是什么, 每一档时间 ps，0 是不限, 自己写的定义）
PROBLEMS = {
    "bcd8": ("八位二进制变成三位十进制数码", (0, 1500, 1000), lambda v: {"h": v["x"] // 100, "t": v["x"] // 10 % 10, "o": v["x"] % 10}),
    "rr8": ("八路轮转仲裁", (0, 1000, 700), rr),
    "med3": ("三个字节取大小居中的", (0, 1500, 1100), lambda v: {"m": sorted((v["a"], v["b"], v["c"]))[1]}),
    "clz32": ("三十二位前导零计数", (0, 1000, 700), lambda v: {"n": 32 - v["x"].bit_length()}),
}

PORTS = {"bcd8": {"x": ("i", 8), "h": ("o", 2), "t": ("o", 4), "o": ("o", 4)}, "rr8": {"req": ("i", 8), "ptr": ("i", 3), "gnt": ("o", 8)}, "med3": {"a": ("i", 8), "b": ("i", 8), "c": ("i", 8), "m": ("o", 8)}, "clz32": {"x": ("i", 32), "n": ("o", 6)}}


# ───────────────────────── 裁判 ─────────────────────────
def every(top: str, m: dict) -> str | None:
    """全部输入，和自己写的定义比。"""
    ins = [(k, i) for k, p in m["ports"].items() if p["direction"] == "input" for i in range(len(p["bits"]))]
    if len(ins) > 16:
        import judges
        return judges.every({"net": m}) if top == "med3" else None
    n = 1 << len(ins)
    vec = [{} for _ in range(n)]
    for j in range(n):
        for b, (k, i) in enumerate(ins):
            vec[j][k] = vec[j].get(k, 0) | (j >> b & 1) << i
    wave = {}
    for b, (k, i) in enumerate(ins):
        wave.setdefault(k, []).append(sum(((1 << (1 << b)) - 1) << (j + (1 << b)) for j in range(0, n, 2 << b)))
    out = J.value(m, wave, (1 << n) - 1)
    for j, v in enumerate(vec):
        want = PROBLEMS[top][2](v)
        for k, bits in out.items():
            got = sum((x >> j & 1) << i for i, x in enumerate(bits))
            if got != want[k]:
                return f"{'，'.join(f'{a}={x:#x}' for a, x in v.items())}：{k} 应当是 {want[k]:#x}，网表给出 {got:#x}"
    return None


def judge(top: str, m: dict) -> tuple[str | None, float, float]:
    """→（哪里不对，面积，延迟）。没有错就是 None。"""
    strange = sorted({c["type"] for c in m["cells"].values() if c["type"] not in C.INFO})
    if strange:
        return f"库里没有 {strange[0]}", 0, 0
    if bad := C.faults(m):
        return "；".join(bad[:2]), 0, 0
    if {k: (p["direction"][0], len(p["bits"])) for k, p in m["ports"].items()} != PORTS[top]:
        return "端口的名字、方向或者位宽和题目不一样", 0, 0
    if top == "clz32":
        e = J.check(m, PROBLEMS[top][2])
        if not e:
            ok, say = J.prove(m, f"asic/hand/llm/rtl/{top}.sv", top)
            e = None if ok else say
    else:
        e = every(top, m)
    return e, C.area(m), J.timing(m)


# ───────────────────────── 交上来的东西 ─────────────────────────
def entries(top: str, path: Path) -> list[tuple[str, dict]]:
    """一份东西能变成好几份网表：RTL 综合几百次，程序每一档各给一份。"""
    if path.suffix == ".sv":
        import toolside
        f = path.resolve()
        rows = toolside.sweep(f"arena_{path.stem}", [str(f.relative_to(C.ROOT)) if f.is_relative_to(C.ROOT) else str(f)], top)
        out = []
        for t in PROBLEMS[top][1]:
            fit = sorted((r for r in rows if not t or r["delay"] <= t), key=lambda r: (r["area"], r["delay"]))
            out += [(r["how"], r["net"]) for r in fit[:1]]
        return out
    if path.suffix == ".v":
        return [(path.name, C.read(path, top))]
    if path.suffix == ".py":
        sp = importlib.util.spec_from_file_location("entry", path)
        mod = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(mod)
        return [(f"build({t})", mod.build(t).module()) for t in PROBLEMS[top][1]]
    sys.exit("只收 .sv、.v、.py")


def best_of(folder: Path, top: str, t: int) -> tuple[float, float] | None:
    f = folder / f"{top}_{t}.v"
    if not f.exists():
        return None
    m = C.read(f, top)
    return C.area(m), J.timing(m)


def ideas() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else {}


def tool_best(top: str, t: int, plain: bool) -> tuple[float, float, str] | None:
    rows = [(v[str(t)][0], v[str(t)][1], k) for k, v in ideas().get(top, {}).items() if v.get(str(t)) and (k == top) == plain]
    return min(rows) if rows else None


def tool_given(top: str, t: int) -> tuple[float, float] | None:
    """书上网表的结构写成式子，也交给工具，它做到多小。"""
    r = json.loads(GIVEN.read_text(encoding="utf-8")).get(top, {}).get(str(t)) if GIVEN.exists() else None
    return tuple(r[:2]) if r else None


def tool_all(top: str, t: int) -> tuple | None:
    return min((x for x in (tool_best(top, t, True), tool_best(top, t, False), tool_given(top, t)) if x), default=None)


pad = lambda t, n: t + " " * (n - sum(2 if ord(c) > 0x2E80 else 1 for c in t))
say = lambda r: "—" if not r else f"{r[0]:.0f} @{r[1]:.0f}"
lim = lambda t: f"{t} ps" if t else "不限"


def board() -> int:
    print(pad("", 7) + pad("时间", 9) + "".join(pad(x, 14) for x in ("照题目写", "换种写法", "给它书的结构", "书上的网表", "你的")) + "书上比工具")
    for top, (_, limits, _) in PROBLEMS.items():
        for i, t in enumerate(limits):
            c, best = best_of(NETS, top, t), tool_all(top, t)
            row = (tool_best(top, t, True), tool_best(top, t, False), tool_given(top, t), c, best_of(MINE, top, t))
            print(pad(top if not i else "", 7) + pad(lim(t), 9) + "".join(pad(say(x), 14) for x in row) + (f"{100 * (c[0] / best[0] - 1):+.0f}%" if best and c else ""))
    print("面积 µm² @ 延迟 ps。前三列是工具：每种写法综合 604 次取最好的一份。没有算连线。\n最后一列：书上的网表和前三列里最小的一份比。")
    return 0


def show_ideas(top: str) -> int:
    got, limits = ideas()[top], PROBLEMS[top][1]
    print(pad("写法", 16) + "".join(pad(lim(t), 14) for t in limits))
    for k in sorted(got, key=lambda k: got[k][str(limits[0])][0] if got[k][str(limits[0])] else 1e9):
        first = (RTL / f"{k}.sv").read_text(encoding="utf-8").split("\n")[0].lstrip("/ ")
        print(pad(k, 16) + "".join(pad(say(got[k][str(t)]), 14) for t in limits) + "\n    " + first)
    return 0


def measure() -> int:
    import toolside
    out = {}
    for top, (_, limits, spec) in PROBLEMS.items():
        out[top] = {}
        for f in sorted(RTL.glob(f"{top}*.sv")):
            if f.stem in ("med3_signed", "med3_rare"):  # 考裁判用的，故意错
                continue
            rows = toolside.sweep(f"arena_{f.stem}", [str(f.relative_to(C.ROOT))], top)
            row = {}
            for t in limits:
                fit = sorted((r for r in rows if not t or r["delay"] <= t), key=lambda r: (r["area"], r["delay"]))
                row[str(t)] = [round(fit[0]["area"], 1), round(fit[0]["delay"]), fit[0]["how"]] if fit else None
                if fit and (e := judge(top, fit[0]["net"])[0]):
                    sys.exit(f"{f.stem}：{e}")
            out[top][f.stem] = row
            print(pad(f.stem, 16) + "   ".join(pad(say(row[str(t)]), 12) for t in limits), flush=True)
    DATA.parent.mkdir(exist_ok=True)
    DATA.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("PASS  全部写法都过了裁判")
    return give()


def give() -> int:
    """把书上每一份网表写成式子，交给工具：结构一样，单元由它自己挑。"""
    import read
    import toolside
    out, folder = {}, J.WORK / "llm" / "given"
    folder.mkdir(parents=True, exist_ok=True)
    for top, (_, limits, _) in PROBLEMS.items():
        rows = []
        for t in limits:
            f = folder / f"{top}_{t}.sv"
            f.write_text(read.rtl(C.read(NETS / f"{top}_{t}.v", top), top), encoding="utf-8")
            rows += [(r["area"], r["delay"], f"{f.stem}，{r['how']}", r["net"]) for r in toolside.sweep(f"given_{f.stem}", [str(f.relative_to(C.ROOT))], top)]
        out[top] = {}
        for t in limits:
            fit = sorted((r for r in rows if not t or r[1] <= t), key=lambda r: r[:2])
            out[top][str(t)] = [round(fit[0][0], 1), round(fit[0][1]), fit[0][2]] if fit else None
            if fit and (e := judge(top, fit[0][3])[0]):
                sys.exit(f"{top}，书上的结构：{e}")
        print(pad(top, 16) + "   ".join(pad(say(tool_), 12) for tool_ in out[top].values()), flush=True)
    GIVEN.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("PASS  书上的结构写成式子，工具做出来的也都过了裁判")
    return 0


def submit(top: str, path: Path) -> int:
    ours = path.resolve().is_relative_to(HERE)              # 书里现成的文件：只走一遍给人看，不记成你的成绩
    good, now = 0, {}
    for how, m in entries(top, path):
        e, a, d = judge(top, m)
        if e:
            print(f"拦下  {how}：{e}")
            continue
        good += 1
        print(f"放行  {how}：{a:.0f} µm²，{d:.0f} ps")
        for t in PROBLEMS[top][1]:
            if (not t or d <= t) and (t not in now or a < now[t][0] - 0.01):
                now[t] = (a, d)
                old = best_of(MINE, top, t)
                if not ours and (not old or a < old[0] - 0.01):
                    MINE.mkdir(parents=True, exist_ok=True)
                    C.write({**m, "top": top}, MINE / f"{top}_{t}.v")
    for t in PROBLEMS[top][1] if good else ():
        me, tool, book = now.get(t), tool_all(top, t), best_of(NETS, top, t)
        if me:
            print(f"  {pad(lim(t), 9)}这一份 {say(me)}，工具最好 {say(tool)}，书上 {say(book)}：" + ("比书上的还小！" if book and me[0] < book[0] - 0.01 else "赢了工具" if not tool or me[0] < tool[0] - 0.1 else "还没有赢工具"))
        else:
            print(f"  {pad(lim(t), 9)}这一档还没有赶上")
    if good and ours:
        print("（书里现成的文件，不记进成绩榜）")
    return 0 if good else 1


def nets() -> int:
    """书上的每一份网表，裁判重新看一遍。"""
    bad = 0
    for top, (_, limits, _) in PROBLEMS.items():
        for t in limits:
            f = NETS / f"{top}_{t}.v"
            e, a, d = judge(top, C.read(f, top)) if f.exists() else ("没有这一份", 0, 0)
            e = e or (f"{d:.0f} ps，超过了 {t}" if t and d > t else None)
            bad += bool(e)
            print(f"{'FAIL' if e else 'PASS'}  {f.name:<14}{e or f'{a:.0f} µm²，{d:.0f} ps'}")
    return int(bool(bad))


def main(argv: list[str]) -> int:
    if not argv:
        return board()
    if argv[0] == "nets":
        return nets()
    if argv[0] == "measure":
        return measure()
    if argv[0] == "ideas" and len(argv) == 2 and argv[1] in PROBLEMS:
        return show_ideas(argv[1])
    if argv[0] in PROBLEMS and len(argv) == 2:
        return submit(argv[0], Path(argv[1]))
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
