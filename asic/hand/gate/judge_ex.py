"""检查练习：python3 judge_ex.py 名字 目录（ex 或 sol）。make ex-NAME 用的就是它。

每一项先打印量到的数，再说合不合格；全部合格最后一行是 PASS。只看功能、面积、延迟，不管你用什么办法做到。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import alu_hand  # noqa: E402
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import mine  # noqa: E402
import prefix  # noqa: E402
import rival  # noqa: E402
import tune  # noqa: E402

RTL = "asic/hand/gate/rtl/"
good = True


def verdict(ok: bool, text: str) -> bool:
    global good
    good &= bool(ok)
    print(("  ok    " if ok else "  不对  ") + text, flush=True)
    return bool(ok)


def right(m: dict, spec, src=None, top: str = "") -> bool:
    bad = J.check(m, spec)
    if not verdict(bad is None, "两万组随机输入全对" if bad is None else bad):
        return False
    if src:
        ok, say = J.prove(m, src, top)
        return verdict(ok, "和 RTL 证明等价" if ok else say)
    return True


def best_tool(block: str, third: bool = True) -> dict[float, float]:
    """工具一方录下来的成绩：{目标延迟: 最小面积}。third：拿到手工结构的那几方也算。"""
    out: dict[float, float] = {}
    for r in json.loads((HERE / "data" / f"{block}.json").read_text(encoding="utf-8"))["rows"]:
        if r["side"] != "手工" and (third or r["side"] != "工具，同样的结构"):
            out[r["target"]] = min(out.get(r["target"], 1e9), r["area"])
    return out


def eq32(d: str) -> None:
    m = mine.load("eq32", d)
    if right(m, lambda v: {"eq": int(v["a"] == v["b"])}, RTL + "eq32.sv", "eq32"):
        a, t = C.area(m), J.timing(m)
        verdict(a <= 360, f"面积 {a:.0f} µm²（不超过 360）")
        verdict(t <= 800, f"延迟 {t:.0f} ps（不超过 800）")


def lt32(d: str) -> None:
    m = mine.load("lt32", d)
    if right(m, lambda v: {"lt": int(v["a"] < v["b"])}, RTL + "lt32.sv", "lt32"):
        tool, r = best_tool("lt", third=False)[1200], tune.tune(m, [1200], moves=300_000)
        if verdict(bool(r), "调过大小号以后能进 1200 ps" if r else f"调过大小号还是进不了 1200 ps（没有调的时候 {J.timing(m):.0f} ps）"):
            verdict(r[0]["area"] < tool, f"1200 ps 以内最小 {r[0]['area']:.0f} µm²，工具从 a < b 综合出来最好的一份 {tool:.0f} µm²")


def zbbctl(d: str) -> None:
    src = ["cpu/common/alu_pkg.sv", f"asic/hand/gate/{d}/zbbctl.sv"]
    recipes = ("area", "A0", "A1", "A2", "A3", "A4")
    ctl = min((rival.synth("zbbctl", src, "alu_ctl", "", r, 1000) for r in recipes), key=C.area)
    old = min((rival.synth("alu_ctl", alu_hand.CTL, "alu_ctl", "", r, 1000) for r in recipes), key=C.area)
    nodes = prefix.named("bk", 32)
    m, before = alu_hand.alu(nodes, ctl=ctl), alu_hand.alu(nodes, ctl=old)
    full = (1 << 32) - 1

    def spec(v):
        a, b = v["a"], v["b"]
        return {"y": {15: a & ~b, 14: a | ~b, 12: ~(a ^ b)}[v["op"]] & full} if v["op"] in (12, 14, 15) else alu_hand.spec(v)
    for op, name in ((15, "andn"), (14, "orn"), (12, "xnor")):
        bad = J.check(m, spec, n=3000, legal=lambda v, op=op: v["op"] == op)
        verdict(bad is None, f"{name}：" + ("随机输入全对" if bad is None else bad))
    bad = J.check(m, spec, legal=lambda v: v["op"] not in (12, 14, 15))
    verdict(bad is None, "其他编码：" + ("和原来一样" if bad is None else bad))
    more = C.area(m) - C.area(before)
    verdict(more <= 45, f"面积 {C.area(before):.0f} → {C.area(m):.0f} µm²，多了 {more:.0f}（不超过 45）")


def mul8(d: str) -> None:
    m, ref = mine.mul8(d), mine.mul8("sol")
    if right(m, lambda v: {"p": v["a"] * v["b"]}, RTL + "mul8.sv", "mul8"):
        verdict(C.area(m) <= C.area(ref) + 0.01, f"面积 {C.area(m):.0f} µm²（不超过 {C.area(ref):.0f}，全加器的个数和挑选的次序无关）")
        t = J.timing(m)
        verdict(t <= 6000, f"延迟 {t:.0f} ps（不超过 6000）")


def myadd(d: str) -> None:
    m = mine.load("myadd", d)
    if right(m, lambda v: {"s": v["a"] + v["b"]}, RTL + "add32.sv", "add32"):
        tool = best_tool("adder")
        rows = {r["target"]: r for r in tune.tune(m, [t for t in tool if t <= 2000], moves=600_000)}
        if not verdict(bool(rows), "调过大小号以后能进 2000 ps" if rows else f"调过大小号还是进不了 2000 ps（没有调的时候 {J.timing(m):.0f} ps）"):
            return
        for t, r in sorted(rows.items()):
            print(f"          {t:.0f} ps 以内：你 {r['area']:.0f} µm²，工具 {tool[t]:.0f} µm²，{100 * (r['area'] / tool[t] - 1):+.0f}%")
        t = min(rows, key=lambda t: rows[t]["area"] / tool[t])
        verdict(rows[t]["area"] <= 0.97 * tool[t], f"最占便宜的是 {t:.0f} ps：比工具小 {100 * (1 - rows[t]['area'] / tool[t]):.0f}%（至少 3%）")


if __name__ == "__main__":
    name, folder = sys.argv[1:3]
    {"eq32": eq32, "lt32": lt32, "zbbctl": zbbctl, "mul8": mul8, "myadd": myadd}[name](folder)
    print(f"PASS  {name}" if good else f"FAIL  {name}")
    sys.exit(not good)
