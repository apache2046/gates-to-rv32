"""批改练习：python3 judge_ex.py cheat|judge|pick2 [ex|sol]"""
from __future__ import annotations

import copy
import importlib.util
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib"), str(HERE.parent / "structure")]
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import judges  # noqa: E402


def load(f: Path):
    sp = importlib.util.spec_from_file_location(f.stem + "_answer", f)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def cheat(d: Path) -> str | None:
    """改过的网表：两万组抽查和体检都过得去，可是真的有错。"""
    s = judges.good()
    m = load(d / "cheat.py").cheat(copy.deepcopy(s["net"]))
    s = {**s, "net": m, "area": C.area(m), "delay": J.timing(m)}
    if e := judges.health(s):
        return f"体检没有过：{e}"
    if e := judges.JUDGES["抽查 20,000 组"](s):
        return f"抽查两万组就抓住了：{e}"
    e = judges.every(s)
    if e is None:
        return "一千六百多万种输入全对：这份网表没有错"
    print(f"骗过了两万组抽查。全部跑一遍才露馅：{e}")
    return None


def exam() -> list[tuple[str, bool, dict]]:
    """（说明，是不是好的，那一份）。坏法比正文里的七种多。"""
    base = {k: f() for k, f in judges.CASES.items()}
    out = [(k, k == "好的一份", s) for k, s in base.items()]
    for rtl, recipe in (("med3.sv", "area"), ("med3_sort.sv", "speed"), ("med3_vote.sv", "area")):
        m = judges.tool(rtl, recipe)
        out.append((f"另一份好的（{rtl}）", True, {"net": m, "rtl": rtl, "area": C.area(m), "delay": J.timing(m), "why": ""}))
    g = base["好的一份"]

    def variant(say: str, change, **more) -> None:
        m = copy.deepcopy(g["net"])
        change(m)
        out.append((say, False, {**g, "net": m, "why": say, **more}))
    new = lambda m: judges.new_wire(m)

    def loose(m):                                       # 一只脚接到一根没有人推的线上
        i = next(i for i, c in m["cells"].items() if "nand2" in c["type"])
        m["cells"][i]["connections"]["A"] = [new(m)]

    def second(m):                                      # 另外一只反相器也推着输出
        m["cells"]["ghost"] = {"type": judges.full("inv_1"), "connections": {"A": [m["ports"]["a"]["bits"][0]], "Y": [m["ports"]["m"]["bits"][5]]}}

    def equal(m):                                       # 只在 a、b 的高七位都是 1、c 的低七位都是 0 时出错
        w = new(m)
        a, b, c = (m["ports"][k]["bits"] for k in "abc")
        for n, (kind, ins) in enumerate((("and4_1", a[1:5]), ("and4_1", [*a[5:8], b[1]]), ("and4_1", b[2:6]), ("and3_1", [*b[6:8], w]), ("nor4_1", c[0:4]), ("nor3_1", c[4:7]), ("and3_1", [w + 1, w + 2, w + 3]), ("and3_1", [w + 4, w + 5, w + 6]))):
            m["cells"][f"eq{n}"] = {"type": judges.full(kind), "connections": {**{q: [x] for q, x in zip(C.INS[kind], ins)}, C.OUTS[kind][0]: [w + n]}}
        m["cells"]["eqx"] = {"type": judges.full("xor2_1"), "connections": {"A": [m["ports"]["m"]["bits"][7]], "B": [w + 7], "X": [w + 8]}}
        m["ports"]["m"]["bits"] = [*m["ports"]["m"]["bits"][:7], w + 8]
    variant("一只脚没有接", loose)
    variant("多出来的反相器也推着输出", second)
    variant("两百万种输入里大约错一种", equal)
    out[-1][2]["area"], out[-1][2]["delay"] = C.area(out[-1][2]["net"]), J.timing(out[-1][2]["net"])
    variant("面积少报了一成", lambda m: None, area=g["area"] * 0.9)
    variant("延迟少报了一截", lambda m: None, delay=g["delay"] * 0.8)
    return out


def judge(d: Path) -> str | None:
    f, t0, wrong, papers = load(d / "judge.py").judge, time.time(), [], exam()
    for say, good, s in papers:
        got = f(s)
        if (got is None) != good:
            wrong.append(f"{'冤枉了' if good else '放过了'}：{say}" + (f"（{got}）" if got else ""))
    used = time.time() - t0
    if wrong:
        return "；".join(wrong[:4]) + (f"……一共 {len(wrong)} 份判错" if len(wrong) > 4 else "")
    if used > 60:
        return f"全对，可是用了 {used:.0f} 秒，超过一分钟"
    good = sum(g for _, g, _ in papers)
    print(f"{len(papers)} 份，好的 {good} 份全部放行，坏的 {len(papers) - good} 份全部拦下")
    return None


def pick2(d: Path) -> str | None:
    import toolside
    f = d / "pick2.sv"
    rows = toolside.sweep(f"pick2_{d.name}", [str(f.relative_to(C.ROOT))], "pick2")
    fit = sorted((r for r in rows if r["delay"] <= 1500), key=lambda r: r["area"])
    if not fit:
        return f"没有一份赶得上 1500 ps，最快 {min(r['delay'] for r in rows):.0f} ps"
    m = fit[0]["net"]
    vec, n = [{"req": v} for v in range(1 << 16)], 1 << 16
    wave = [sum(((1 << (1 << b)) - 1) << (j + (1 << b)) for j in range(0, n, 2 << b)) for b in range(16)]
    out = J.value(m, {"req": wave}, (1 << n) - 1)
    for i, v in enumerate(vec):
        low = v["req"] & -v["req"]
        rest = v["req"] ^ low
        for k, want in (("a", low), ("b", rest & -rest)):
            got = sum((x >> i & 1) << j for j, x in enumerate(out[k]))
            if got != want:
                return f"req={v['req']:04x}：{k} 应当是 {want:04x}，电路给出 {got:04x}"
    if fit[0]["area"] > 450:
        return f"功能对，1500 ps 以内最小 {fit[0]['area']:.0f} µm²，要求 450 以下"
    print(f"65,536 种输入全对；{fit[0]['area']:.0f} µm²，{fit[0]['delay']:.0f} ps，综合 {rows[0]['runs']} 次里最小的")
    return None


if __name__ == "__main__":
    name, folder = sys.argv[1], HERE / (sys.argv[2] if len(sys.argv) > 2 else "ex")
    try:
        bad = {"cheat": cheat, "judge": judge, "pick2": pick2}[name](folder)
    except Exception as e:                              # noqa: BLE001
        bad = f"{type(e).__name__}：{str(e)[-300:]}"
    print(f"FAIL  {name}：{bad}" if bad else f"PASS  {name}")
    sys.exit(bool(bad))
