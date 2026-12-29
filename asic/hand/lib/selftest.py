"""公共代码的自检：每一项都先证明对的能过，再证明故意弄坏的过不了。

    python3 selftest.py            没有装版图工具时，只做布线以前的几项
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402

RTL = "asic/hand/lib/add8.sv"
bad = 0


def say(ok: bool, what: str) -> None:
    global bad
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {what}", flush=True)


def ripple(n: int = 8) -> dict:
    t = C.Net("add8", a=("input", n), b=("input", n), s=("output", n + 1))
    t.s[0], c = (lambda r: (r[1], r[0]))(t.ha_1(t.a[0], t.b[0]))                          # 半加器的输出次序：COUT、SUM
    for i in range(1, n):
        c, t.s[i] = t.fa_1(t.a[i], t.b[i], c, name=f"bit{i}")
    t.s[n] = c
    return t.module()


def regs() -> dict:
    """八位累加器：看有时钟的电路。"""
    t = C.Net("acc8", clk=("input", 1), d=("input", 8), q=("output", 8))
    q, c = t.wires(8), "0"
    for i in range(8):
        c, s = t.fa_1(t.d[i], q[i], c)
        t.dfxtp_1(CLK=t.clk[0], D=s, name=f"q{i}_reg", out=q[i])
        t.q[i] = q[i]
    return t.module()


def main() -> int:
    m = ripple()
    say(J.check(m, lambda v: {"s": v["a"] + v["b"]}) is None, "行波进位加法器：两万组输入全对")
    w = copy.deepcopy(m)
    k = w["cells"]["bit3"]["connections"]
    k["CIN"], k["A"] = k["A"], ["0"]
    r = J.check(w, lambda v: {"s": v["a"] + v["b"]})
    say(r is not None, f"接错一根线，查得出来：{r}")
    ok, msg = J.prove(m, RTL, "add8")
    say(ok, f"和 RTL 证明等价：{msg}")
    ok, msg = J.prove(w, RTL, "add8")
    say(not ok, f"接错的那一份，证明不通过：{msg[:80]}")
    w = copy.deepcopy(m)
    w["cells"]["evil"] = {"type": "sky130_fd_sc_hd__inv_1", "connections": {"A": [w["ports"]["a"]["bits"][0]], "Y": [w["ports"]["s"]["bits"][5]]}}
    try:
        J.prove(w, RTL, "add8")
        say(False, "两个单元推同一根线，应当拒绝")
    except ValueError as e:
        say(True, f"两个单元推同一根线，不肯写也不肯证明：{e}")
    say(J.check(w, lambda v: {"s": v["a"] + v["b"]}) is not None, "同一份坏网表，随机仿真那一关也不放行")
    w = copy.deepcopy(m)                              # 输出脚前面插一只缓冲器：旧线要让出引脚的名字，不然两根线会被并成一根，等价检查还说相等
    old, w["ports"]["s"]["bits"][3] = w["ports"]["s"]["bits"][3], 9000
    w["cells"]["buf3"] = {"type": "sky130_fd_sc_hd__buf_2", "connections": {"A": [old], "X": [9000]}}
    v = C.read(C.write(w, J.WORK / "selftest_buf.v"), "add8")["cells"]
    say(v["buf3"]["connections"]["A"] != v["buf3"]["connections"]["X"] and J.prove(w, RTL, "add8")[0], "输出脚前面插了缓冲器的网表，写出来输入和输出还是两根线")
    t = C.Net("tri", a=("input", 2), e=("input", 2), y=("output", 1))
    t.y[0] = t.einvn_1(t.a[0], t.e[0])
    t.einvn_1(t.a[1], t.e[1], out=t.y[0])
    say(not C.faults(t.module()), "两个三态门合用一根线，不算错")
    ok, msg = J.prove(regs(), "asic/hand/lib/acc8.sv", "acc8")
    say(ok, f"带触发器的也能证明：{msg}")
    for name, x, ck in (("加法器", m, None), ("累加器", regs(), "clk")):
        a, b = J.timing(x), J.opensta(x, clock=ck)["delay"]
        say(abs(a - b) < 0.03 * b, f"{name}：自己的时序程序 {a:.0f} ps，OpenSTA {b:.0f} ps，相差不到 3%")
    t = J.tool("add8", RTL, "add8")
    say(J.check(t, lambda v: {"s": v["a"] + v["b"]}) is None, f"工具综合的同一个加法器：{C.area(t):.0f} µm²、{J.timing(t):.0f} ps；手工的 {C.area(m):.0f} µm²、{J.timing(m):.0f} ps")
    from gds import VENV
    if not (VENV / "bin/openroad").exists():
        print("  没有装版图工具（python3 tools/setup.py --gds），后面几项跳过")
        return bad
    import place
    import pnr
    import signoff
    r = pnr.run({"name": "selftest_tool", "net": m, "util": 0.6, "period": 1500, "repair": False})
    say("error" not in r and r["drc"] == 0, "工具摆：" + pnr.line(r))
    b = place.Block(m, 4, 46)
    b.by_bits()
    first = b.wire()
    est = b.tune(rounds=3, moves=300_000)
    say(b.wire() < first, f"局部搜索：线长从 {first:.0f} 缩到 {b.wire():.0f} µm，估计 {est:.0f} ps")
    r = pnr.run(b.case("selftest_mine"))
    say("error" not in r and r["drc"] == 0 and abs(r["delay"] - est) < 0.08 * est, "自己摆：" + pnr.line(r))
    s = signoff.check("selftest_mine")
    say(s["drc"] == 0 and s["lvs"], f"签核：设计规则 {s['drc']} 处，版图和网表一致（{s['devices']} 个器件）")
    import decks
    gds = pnr.OUT / "selftest_mine" / "add8.gds"
    keep = gds.read_bytes()
    job = lambda: decks.witness(gds, gds.parent / "out.def", [next((pnr.ref() / "techlef").glob("*__nom.tlef")), *sorted((pnr.ref() / "lef").glob("*.lef"))], [pnr.ref() / "gds/sky130_fd_sc_hd.gds"],
                                next((pnr.pdk() / "libs.tech/klayout").rglob("sky130A.map")))
    for layer in ((95, 20), (68, 20)):                 # 在版图里偷偷加一小块：npc 盖住半块电路，或者一段第 1 层金属
        decks.kit().tool(["python", "-c", f"import klayout.db as k; y = k.Layout(); y.read({str(gds)!r}); y.top_cell().shapes(y.layer(*{layer})).insert(k.Box(6000, 5000, 9000, 9000)); y.write({str(gds)!r})"], cwd=gds.parent)
        x, e = job(), decks.errors(gds)
        gds.write_bytes(keep)
        say(x and e, f"版图里多一块 {layer[0]}/{layer[1]}：逐层比对发现 {len(x)} 层不一样，KLayout 的规则报 {len(e)} 条")
    r = pnr.run({**b.case("selftest_overlap"), "place": {i: (0, 0, "R0") for i in b.at}})
    say("error" in r, "所有单元叠在一起，布局检查不放行")
    pg = pnr.OUT / "selftest_mine" / "pg.v"
    text = pg.read_text(encoding="utf-8")
    pg.write_text(text.replace(".A(a[3])", ".A(a[4])", 1), encoding="utf-8")
    s = signoff.check("selftest_mine")
    pg.write_text(text, encoding="utf-8")
    say(not s["lvs"], "网表里改掉一根线，版图比对就不一致")
    c = regs()
    s = pnr.script({"name": "x", "net": m, "util": 0.6, "period": 1500, "improve": False, "routable": True}, m)
    say(not any("improve_placement" in x for x in s) and any("-routability_driven" in x for x in s) and "improve_placement" in pnr.script({"name": "x", "net": m, "util": 0.6, "period": 1500}, m), "improve、routable 两个选项写进了脚本，不写时和以前一样")
    q = pnr.run({"name": "selftest_spread", "net": m, "util": 0.6, "period": 1500, "repair": False, "improve": False, "routable": True})
    say(q.get("drc") == 0, "换一种摆法也布得通：" + pnr.line(q))
    r = pnr.run({"name": "selftest_clock", "net": c, "clock": "clk", "util": 0.5, "period": 3000})
    say("error" not in r and r["drc"] == 0 and r["hold"] > 0, "带时钟的，工具长时钟树：" + pnr.line(r))
    return bad


if __name__ == "__main__":
    n = main()
    print("CHECK PASS：asic/hand/lib" if not n else f"FAIL  {n} 项不对")
    sys.exit(bool(n))
