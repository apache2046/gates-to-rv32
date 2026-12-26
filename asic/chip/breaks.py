"""故意弄坏，看检查抓不抓得住。一项检查如果从来不会报错，它说“通过”就一文不值。

    python3 chip.py tool python breaks.py             全部做一遍（几分钟；要先把 hello 跑完）
    python3 chip.py tool python breaks.py lvs seal    只做这几项

每一项都从做好的 hello 出发，只改一处：版图里画一笔、网表里换两根线、规则里改一个数……再跑平时用的那个检查，它必须报错。
"""
from __future__ import annotations

import contextlib
import io
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

import klayout.db as kdb

import chip
import drc
import extra
import finish
import report

HERE = Path(__file__).resolve().parent
RUN = HERE / "build" / "hello" / "run"
WORK = HERE / "build" / "breaks"
R = kdb.Region


def step(part: str) -> Path:
    d = report.last(RUN, part)
    if not d:
        sys.exit(f"先把 hello 跑完（make hello）：没有找到 {part} 这一步")
    return d


def quiet(f, *a):
    """运行一个平时会打印很多的函数，返回（返回值，它打印了什么）。"""
    s = io.StringIO()
    with contextlib.redirect_stdout(s):
        r = f(*a)
    return r, s.getvalue()


def magic(part: str, script: str, swap: dict[str, Path]) -> Path:
    """Magic 做过的一步，用同样的设置再做一遍，只把它读的文件换掉。返回新的那一步的目录。"""
    old, new = step(part), WORK / "run" / f"99-{part}"
    (new / "reports").mkdir(parents=True, exist_ok=True)
    text = (old / "_env.tcl").read_text(encoding="utf-8")
    for k, v in swap.items():
        text, n = re.subn(rf"^set ::env\({k}\) .*$", f"set ::env({k}) {v}", text, flags=re.M)
        assert n == 1, k
    (new / "_env.tcl").write_text(text, encoding="utf-8")
    cmd = shlex.split((old / "COMMANDS").read_text(encoding="utf-8").splitlines()[0])
    scripts = Path(cmd[-1]).parents[1]
    own = old / script
    env = os.environ | {"_TCL_ENV_IN": str(new / "_env.tcl"), "_MAGIC_SCRIPT": str(own if own.exists() else scripts / "magic" / script), "SCRIPTS_DIR": str(scripts),
                        "STEP_DIR": str(new)}
    subprocess.run(cmd, cwd=new, env=env, stdout=(new / "log").open("w"), stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    return new


def netgen(spice: Path) -> str:
    """拿一份从版图抽出来的网表，照流程里的办法和逻辑网表比。返回报告的最后一句。"""
    old = step("netgen-lvs")
    script = (old / "lvs_script.lvs").read_text(encoding="utf-8")
    for a, b in ((step("magic-spiceextraction") / "chip_top.spice", spice), (old / "reports" / "lvs.netgen.rpt", WORK / "lvs.rpt")):
        assert str(a) in script, a
        script = script.replace(str(a), str(b))
    (WORK / "lvs.tcl").write_text(script, encoding="utf-8")
    (WORK / "lvs.rpt").unlink(missing_ok=True)
    subprocess.run(["netgen", "-noconsole", "-batch", "source", str(WORK / "lvs.tcl")], cwd=WORK, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    return " ".join((WORK / "lvs.rpt").read_text(encoding="utf-8", errors="replace").strip().splitlines()[-2:]).strip(" .")


# ───────────────────────────────── 版图里动一笔 ─────────────────────────────────
def rules(tables: str, change) -> tuple[bool, str]:
    run = drc.Run(step("chip-filler") / "chip_top.gds", "", tables, more=False, change=change)
    run.main_deck()
    bad = {r: d.count() for r, (_, d) in run.found.items() if d.count()}
    return bool(bad), "、".join(f"{r} {n} 处" for r, n in bad.items())


def too_close(ly: kdb.Layout, top: kdb.Cell) -> None:
    """核心里找一段旁边空着的 Metal2，离它 0.15 µm 再画一小块。"""
    core = kdb.DBox(500, 500, 1260, 1260).to_itype(ly.dbu)
    wires = R(top.begin_shapes_rec_touching(ly.layer(10, 0), core)).merged()
    for p in wires.each():
        b = p.bbox()
        new = kdb.Box(b.right + 150, b.top - 1000, b.right + 400, b.top)
        if b.height() > 2000 and b.width() < 1000 and b.inside(core) and (wires & R(new.enlarged(140, 140))).is_empty():
            top.shapes(ly.layer(10, 0)).insert(new)
            return
    sys.exit("没有找到能动手的地方")


def magic_gap() -> tuple[bool, str]:
    """同样的一处毛病，Magic 也要发现。"""
    ly = kdb.Layout(True)
    ly.read(str(step("chip-magicdrc") / "metal_only.gds"))
    too_close(ly, ly.top_cell())
    ly.write(str(WORK / "gap.gds"))
    magic("chip-magicdrc", "drc_routing.tcl", {"CURRENT_GDS": WORK / "gap.gds"})
    ok, say = report.magic_drc(WORK / "run", {})
    rule = re.search(r"-\n([^\n]+\([^\n]+\))\n-", (WORK / "run" / "99-chip-magicdrc" / "reports" / "drc.magic.rpt").read_text(encoding="utf-8"))
    return not ok and rule is not None, say + ("：" + rule[1] if rule else "")


def cut(ly: kdb.Layout, top: kdb.Cell) -> None:
    """封口环左边那一段切开一道 2 µm 的缝，每一层都切。"""
    slot = R(kdb.DBox(-10, 700, 60, 702).to_itype(ly.dbu))
    c = ly.cell("sealring")
    for li in ly.layer_indexes():
        if ly.get_info(li).layer not in (39, 189):              # 芯片边界和“这里是封口环”只是标记，不是图形
            r = R(c.shapes(li))
            c.shapes(li).clear()
            c.shapes(li).insert(r - slot)


def loose_pad() -> tuple[bool, str]:
    """把一个 3.3 V 打线焊盘和它的 IO 单元切开 1 µm。"""
    ly = kdb.Layout(True)
    ly.read(str(step("chip-filler") / "chip_top.gds"))
    top = ly.top_cell()
    name = next(s for s in top.shapes(ly.layer(134, 25)).each(kdb.Shapes.STexts) if s.text_string == "IOVDD")
    c, w = name.text_dpos, ly.top_cell().dbbox()
    # 焊盘中心到 IO 单元 35 µm，朝芯片里面的方向；哪条边近，就是哪条边上的焊盘
    d = min((c.x, (1, 0)), (c.y, (0, 1)), (w.right - c.x, (-1, 0)), (w.top - c.y, (0, -1)))[1]
    m = kdb.DPoint(c.x + 35.5 * d[0], c.y + 35.5 * d[1])
    half = (0.5, 40) if d[0] else (40, 0.5)
    slot = kdb.DBox(m.x - half[0], m.y - half[1], m.x + half[0], m.y + half[1]).to_itype(ly.dbu)
    for n, _ in finish.METALS:
        li = ly.layer(n, 0)
        for inst in list(top.each_touching_inst(slot)):          # 只有这两个单元挨着这道缝：各自换成切过的一份
            t, cell = inst.dcplx_trans, inst.cell
            if cell.name.startswith(("bondpad", "sg13g2_IOPad")):
                own = ly.create_cell("cut_" + cell.name)
                own.copy_tree(cell)
                own.flatten(True)
                top.insert(kdb.DCellInstArray(own.cell_index(), t))
                inst.delete()
        for own in [i.cell for i in top.each_touching_inst(slot) if i.cell.name.startswith("cut_")]:
            t = next(i.dcplx_trans for i in top.each_inst() if i.cell.name == own.name)
            r = R(own.shapes(li))
            own.shapes(li).clear()
            own.shapes(li).insert(r - R(slot).transformed(kdb.ICplxTrans(t.inverted(), ly.dbu)))
    ok, say = finish.probe(ly)
    return not ok, say + "。LVS 却说：" + loose_pad_lvs()


def loose_pad_lvs() -> str:
    """同一个焊盘，在 LVS 看的那份版图里也往外挪 5 µm，挨不着 IO 单元了。LVS 发现得了吗？"""
    text = (step("magic-spiceextraction") / "_env.tcl").read_text(encoding="utf-8")
    src = Path(re.search(r"^set ::env\(CURRENT_DEF\) (.*)$", text, re.M)[1])
    t, n = re.subn(r"(- IO_BOND_p01_iovdd \S+ \+ FIXED \( )(\d+)", lambda m: m[1] + str(int(m[2]) - 5000), src.read_text(encoding="utf-8"))
    assert n == 1
    (WORK / "loose.def").write_text(t, encoding="utf-8")
    return netgen(magic("magic-spiceextraction", "extract_spice.tcl", {"CURRENT_DEF": WORK / "loose.def"}) / "chip_top.spice")


def unfilled() -> tuple[bool, str]:
    """左下角 800 × 800 µm 里的 Metal3 填充全部擦掉。"""
    ly = kdb.Layout(True)
    ly.read(str(step("chip-filler") / "chip_top.gds"))
    top, li = ly.top_cell(), ly.layer(30, 22)
    window = R(kdb.DBox(0, 0, 800, 800).to_itype(ly.dbu))
    r = R(top.begin_shapes_rec(li))
    ly.clear_layer(li)
    top.shapes(li).insert(r.outside(window))
    out = WORK / "unfilled.gds"
    ly.write(str(out))
    _, text = quiet(finish.density, out)
    return "FAIL" in text, "；".join(re.findall(r"错 (\S+：\S+ \S+ %)", text))


def sliver() -> tuple[bool, str]:
    """Metal3 的填充里留下 5 nm 宽的一条。finish.py 真的这样弄出来过：Magic 把一块写成挨着的两条，抽稀的时候只抽走了大的。
    IHP 的主要规则看得见吗？"""
    def leave(ly: kdb.Layout, top: kdb.Cell) -> None:
        top.shapes(ly.layer(30, 22)).insert(kdb.DBox(1491.075, 268.975, 1492.27, 268.98).to_itype(ly.dbu))
    ly = kdb.Layout(True)
    ly.read(str(step("chip-filler") / "chip_top.gds"))
    leave(ly, ly.top_cell())
    ly.write(str(WORK / "sliver.gds"))
    bad = {k: v[0] for k, v in extra.check(WORK / "sliver.gds", r"^M\dFil").items() if v[0]}
    return bool(bad), "、".join(f"{k} {n} 处" for k, n in bad.items()) + "。主要的那份规则却说：" + (rules("metalnfiller", leave)[1] or "0 处")


# ───────────────────────────────── 别的地方动一下 ─────────────────────────────────
def swapped_pads() -> tuple[bool, str]:
    """清单上把 15、16 号引脚的两行对调，等于版图里两个焊盘摆反了。"""
    t = (HERE / "gen" / "ring.csv").read_text(encoding="utf-8").splitlines()
    a, b = (next(i for i, x in enumerate(t) if x.split(",")[2] == n) for n in ("15", "16"))
    x, y = t[a].split(","), t[b].split(",")
    x[2:], y[2:] = y[2:], x[2:]
    t[a], t[b] = ",".join(x), ",".join(y)
    (WORK / "ring.csv").write_text("\n".join(t) + "\n", encoding="utf-8")
    rc, text = quiet(finish.pads, step("chip-filler") / "chip_top.gds", WORK / "ring.csv", WORK / "pads.csv")
    return rc != 0, text.strip()


def swapped_wires() -> tuple[bool, str]:
    """从版图抽出来的网表里，把绿灯和蓝灯两个焊盘的控制线对调。"""
    spice = step("magic-spiceextraction") / "chip_top.spice"
    t = spice.read_text(encoding="utf-8")
    pad = {n: re.search(rf"^X{n} (\S+) (\S+) .*$", t, re.M) for n in ("p40_led_g_n", "p41_led_b_n")}
    g, b = pad.values()
    t = t.replace(g[0], g[0].replace(g[2], b[2], 1)).replace(b[0], b[0].replace(b[2], g[2], 1))
    (WORK / "swapped.spice").write_text(t, encoding="utf-8")
    end = netgen(WORK / "swapped.spice")
    return "match uniquely" not in end, end


def wrong_rule() -> tuple[bool, str]:
    """规则里 Metal1 的最小间距从 0.18 改成 0.16，再考一遍 PDK 的考题。"""
    real = finish.rule_values
    finish.rule_values = lambda: real() | {"M1_b": 0.16}
    try:
        rc, text = quiet(drc.selftest, ["metal1"])
    finally:
        finish.rule_values = real
    return rc != 0, " ".join(text.split("\n")[0].split())


def half_done() -> tuple[bool, str]:
    """Magic 做到一半被停掉，留下一份空的报告。"""
    d = WORK / "run" / "99-chip-magicdrc" / "reports"
    d.mkdir(parents=True, exist_ok=True)
    (d / "drc.magic.rpt").write_text("", encoding="utf-8")
    ok, say = report.magic_drc(WORK / "run", {"magic__drc_error__count": 0})
    return not ok, say


RAM = {
    "哪一格的选择信号没有晚一拍": ("always_ff @(posedge clk) sel <= raddr[NW-1:0];", "assign sel = raddr[NW-1:0];"),
    "写的时候没有选格子": (" << (waddr[NW-1:0] * WIDTH)", ""),
    "按字节写没有接上": (".A_BM(W'(mask))", ".A_BM({W{1'b1}})"),
    "有一半写不进去": (".A_WEN(we),", ".A_WEN(we & waddr[0]),"),
    "一根地址线接死了": (".B_ADDR(A'(raddr))", ".B_ADDR(A'(raddr) & ~A'(4))"),
    "每一列都写最低的几位": (".wdata(wdata[32*k +: W])", ".wdata(W'(wdata))"),
}


def broken_ram() -> tuple[bool, str]:
    """SRAM 宏的包装弄坏六种样子，和普通数组对着比的测试台都要发现。编译不过去的不算发现。"""
    src, missed = (HERE / "rtl" / "ram.sv").read_text(encoding="utf-8"), []
    for what, (old, new) in RAM.items():
        assert src.count(old) == 1, what
        (WORK / "ram.sv").write_text(src.replace(old, new), encoding="utf-8")
        if "FAIL" not in chip.sim_ram(WORK / "ram.sv")[1]:
            missed.append(what)
    return not missed, f"{len(RAM)} 种弄坏的办法" + ("，漏掉了：" + "、".join(missed) if missed else "都发现了")


CASES = {
    "gap": ("Metal2 的两根线只隔 0.15 µm", lambda: rules("metaln", too_close)),
    "magic": ("同一处毛病，换 Magic 来查", magic_gap),
    "seal": ("封口环上切开一道 2 µm 的缝", lambda: rules("sealring", cut)),
    "fill": ("一个角上的 Metal3 没有填充", unfilled),
    "sliver": ("填充里留下 5 nm 宽的一条", sliver),
    "loose": ("一个 3.3 V 焊盘没有接上", loose_pad),
    "order": ("两个焊盘摆反了", swapped_pads),
    "lvs": ("两盏灯的控制线接反了", swapped_wires),
    "rule": ("规则文件里抄错一个数", wrong_rule),
    "half": ("检查做到一半就断了", half_done),
    "ram": ("SRAM 宏的包装写错", broken_ram),
}


def main(argv: list[str]) -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    missed = 0
    for k, (what, f) in CASES.items():
        if argv and k not in argv:
            continue
        t0 = time.time()
        caught, say = f()
        missed += not caught
        print(f"{'抓住了' if caught else '没抓住'}  {what:<24}{time.time() - t0:5.0f} s   {say[:160]}", flush=True)
    print("PASS  每一处都抓住了" if not missed else f"FAIL  {missed} 处没有抓住")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
