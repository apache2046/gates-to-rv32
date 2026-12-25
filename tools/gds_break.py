"""故意把计数器的版图或网表弄坏，看各种检查怎么报。只用标准库。

    python3 tools/gds_break.py drc        在版图的空地上画四样不合规则的东西，跑 DRC
    python3 tools/gds_break.py open       把时钟线剪断 0.4 µm，跑 DRC 和 LVS
    python3 tools/gds_break.py short      在两根线之间加一小块 0.2 µm 的金属，跑 DRC 和 LVS
    python3 tools/gds_break.py swap       版图不动，网表里把一个与非门换成或非门，跑 LVS
    python3 tools/gds_break.py dense      把第 3 层金属铺满八成，看密度检查
    python3 tools/gds_break.py none       什么都不改（对照：应当全部通过）
    python3 tools/gds_break.py all        上面几种都跑
    python3 tools/gds_break.py antenna [rv32 [run]]    拿处理器“布完线、还没有修天线”的那份版图查一遍天线（要先跑好 make gds D=rv32）

要先跑好 make gds D=counter。结果在 asic/gds/build/counter/broken/<名字>/ 。
做法：GDS 是一串记录，把几条记录删掉或者插进去就是一份新的版图（见下面的 edit_gds）；再用流程里那一步自己的
配置把检查重跑一遍，只把输入换成改过的文件。
"""
from __future__ import annotations

import json
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import ROOT  # noqa: E402
from gds import BUILD, GDS, klayout_bin, native_env, step_dirs, step_id  # noqa: E402
from gds_read import GDS_BGNSTR, GDS_BOUNDARY, GDS_DATATYPE, GDS_ENDEL, GDS_ENDSTR, GDS_LAYER, GDS_STRNAME, GDS_XY  # noqa: E402
from setup_gds import VENV  # noqa: E402

RUN = BUILD / "counter" / "run"
OUT = BUILD / "counter" / "broken"
MET1, VIA, MET2, MET3 = (68, 20), (68, 44), (69, 20), (70, 20)      # sky130 的层号：第 1 层金属、通孔、第 2、第 3 层金属
Box = tuple[float, float, float, float]                    # x0, y0, x1, y1，微米

# ── 要画的错误（坐标都落在版图上方的空地里；开路、短路的两处在布线里）──
BAD = [
    ("线太细", MET1, [(8.0, 41.5, 8.10, 43.5)], "宽 0.10 µm，规则要 0.14 µm"),
    ("两根线靠得太近", MET1, [(13.0, 41.5, 13.2, 43.5), (13.3, 41.5, 13.5, 43.5)], "隔 0.10 µm，规则要 0.14 µm"),
    ("一块金属太小", MET1, [(18.0, 42.4, 18.2, 42.6)], "0.04 µm²，规则要 0.083 µm²"),
    ("金属没有包住通孔", None, [(23.0, 42.0, 23.26, 43.0)], "通孔有一半露在金属外面"),
]
BAD_VIA = (23.18, 42.42, 23.33, 42.57)
CUT_AT, CUT = (21.39, 20.0), (20.0, 20.4)                  # 时钟线 clk 在第 2 层金属上的一段：剪掉 y = 20.0–20.4
BRIDGE: Box = (16.36, 25.0, 16.76, 25.2)                   # net2 和 _21_ 两根竖线（各宽 0.14 µm）相隔 0.32 µm，中间搭一块


# ───────────────────────────────── 改 GDS ─────────────────────────────────
def records(data: bytes):
    """逐条给出 (起点, 终点, 类型, 数据)。"""
    p = 0
    while p + 4 <= len(data):
        n, kind = struct.unpack_from(">HB", data, p)
        if n < 4:
            return
        yield p, p + n, kind, data[p + 4: p + n]
        p += n


def boundary(layer: tuple[int, int], pts: list[tuple[int, int]]) -> bytes:
    """一个多边形写成五条记录：BOUNDARY、LAYER、DATATYPE、XY（首尾同一点）、ENDEL。"""
    xy = [c for p in pts + pts[:1] for c in p]
    return (struct.pack(">HBB", 4, GDS_BOUNDARY, 0) + struct.pack(">HBBh", 6, GDS_LAYER, 2, layer[0]) + struct.pack(">HBBh", 6, GDS_DATATYPE, 2, layer[1])
            + struct.pack(f">HBB{len(xy)}i", 4 + 4 * len(xy), GDS_XY, 3, *xy) + struct.pack(">HBB", 4, GDS_ENDEL, 0))


def clip(pts: list[tuple[int, int]], y: int, keep_below: bool) -> list[tuple[int, int]]:
    """用一条水平线把多边形切开，留下一边。"""
    ok = (lambda p: p[1] <= y) if keep_below else (lambda p: p[1] >= y)
    out = []
    for a, b in zip(pts, pts[1:] + pts[:1]):
        if ok(a):
            out.append(a)
        if ok(a) != ok(b):
            out.append((a[0] + (b[0] - a[0]) * (y - a[1]) // (b[1] - a[1]), y))
    return out


def edit_gds(src: Path, dst: Path, top: str, add: list[tuple[tuple[int, int], Box]] = (), cut: tuple[tuple[float, float], tuple[float, float]] | None = None, dbu: float = 0.001) -> None:
    """在顶层单元里加几个矩形；或者把压在某一点上的第 2 层金属多边形剪掉一段。"""
    data = src.read_bytes()
    out, name, last = bytearray(), "", 0
    elem = None                                            # 正在读的多边形：[起点, 层, 类型, 点]
    done = cut is None
    u = lambda v: round(v / dbu)                           # noqa: E731  微米 → 数据库单位
    for p, q, kind, body in records(data):
        if kind == GDS_STRNAME:
            name = body.rstrip(b"\0").decode()
        elif kind == GDS_BOUNDARY:
            elem = [p, 0, 0, []]
        elif elem and kind == GDS_LAYER:
            elem[1] = struct.unpack(">h", body)[0]
        elif elem and kind == GDS_DATATYPE:
            elem[2] = struct.unpack(">h", body)[0]
        elif elem and kind == GDS_XY:
            v = struct.unpack(f">{len(body) // 4}i", body)
            elem[3] = list(zip(v[0::2], v[1::2]))[:-1]
        elif elem and kind == GDS_ENDEL:
            if not done and name == top and (elem[1], elem[2]) == MET2:
                xs, ys = [a[0] for a in elem[3]], [a[1] for a in elem[3]]
                (cx, cy), (y0, y1) = cut
                if min(xs) <= u(cx) <= max(xs) and min(ys) <= u(cy) <= max(ys):
                    out += data[last:elem[0]] + boundary(MET2, clip(elem[3], u(y0), True)) + boundary(MET2, clip(elem[3], u(y1), False))
                    last, done = q, True
            elem = None
        elif kind == GDS_ENDSTR and name == top:
            out += data[last:p]
            for layer, (x0, y0, x1, y1) in add:
                out += boundary(layer, [(u(x0), u(y0)), (u(x1), u(y0)), (u(x1), u(y1)), (u(x0), u(y1))])
            last = p
        elif kind == GDS_BGNSTR:
            elem = None
    if not done:
        sys.exit("没有找到要剪的那根线；版图和写这个脚本时不一样了，用 tools/gds_read.py 重新找一处")
    dst.write_bytes(bytes(out) + data[last:])


# ───────────────────────────────── 重跑一步 ─────────────────────────────────
def rerun(sid: str, out: Path, views: dict[str, Path], over: dict | None = None, run: Path = RUN) -> Path:
    """用上次运行里这一步的配置和输入重跑一遍，只换掉 views 里的文件和 over 里的变量。"""
    src = next((d for d in step_dirs(run) if step_id(d) == sid), None)
    if src is None:
        sys.exit(f"{run.relative_to(ROOT)} 里没有 {sid} 这一步")
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    cfg = json.loads((src / "config.json").read_text())
    cfg.update(over or {})
    st = json.loads((src / "state_in.json").read_text())
    st.update({k: str(v) for k, v in views.items()})
    (out / "in_config.json").write_text(json.dumps(cfg, indent=1))
    (out / "in_state.json").write_text(json.dumps(st, indent=1))
    cmd = [str(VENV / "bin" / "python"), "-B", "-m", "librelane.steps", "run", "--id", sid, "-c", str(out / "in_config.json"), "-i", str(out / "in_state.json"),
           "-o", str(out), "--condensed", "--hide-progress-bar"]
    r = subprocess.run(cmd, cwd=GDS, env=native_env(4), capture_output=True, text=True)
    (out / "log.txt").write_text(r.stdout + r.stderr)
    if r.returncode:
        print(f"  {sid} 没有跑完，见 {(out / 'log.txt').relative_to(ROOT)}")
    return out


def magic_drc(rpt: Path) -> dict[str, list[Box]]:
    """Magic 的 DRC 报告：规则名、横线、一串坐标、横线。"""
    res: dict[str, list[Box]] = {}
    rule = ""
    for t in rpt.read_text().splitlines()[2:]:
        m = re.match(r"\s*(-?[\d.]+)um (-?[\d.]+)um (-?[\d.]+)um (-?[\d.]+)um", t)
        if m:
            res.setdefault(rule, []).append(tuple(map(float, m.groups())))
        elif t.strip() and not t.startswith(("-----", "[INFO]")):
            rule = t.strip()
    return res


def run_drc(gds: Path, out: Path) -> None:
    """签核用的 Magic 整套规则；再用自己写的五条（tools/gds_rules.py）查同一份版图，看两边说的是不是同一处。"""
    d = rerun("Magic.DRC", out / "magic-drc", {"gds": gds})
    rpt = d / "reports" / "drc.magic.rpt"
    if rpt.exists():
        res = magic_drc(rpt)
        print(f"  Magic DRC：{sum(map(len, res.values()))} 处" + ("" if res else "，干净"))
        for rule, boxes in res.items():
            print(f"    {rule[:80]}")
            print(f"        {len(boxes)} 个框，第一个 x {boxes[0][0]:.3f}–{boxes[0][2]:.3f}  y {boxes[0][1]:.3f}–{boxes[0][3]:.3f}")
    r = subprocess.run([str(VENV / "bin" / "python"), "-B", str(ROOT / "tools" / "gds_rules.py"), str(gds)], capture_output=True, text=True)
    hits = [x for x in r.stdout.splitlines()[1:] if "没有错" not in x]
    print("  自己写的五条：" + ("没有错" if not hits else ""))
    for x in hits:
        print("  " + x)
    if klayout_bin():
        d = rerun("KLayout.DRC", out / "klayout-drc", {"gds": gds})
        js = next(d.glob("reports/*.json"), None)
        if js:
            res = {k: len(v) if isinstance(v, list) else v for k, v in json.loads(js.read_text()).items() if v}
            print(f"  KLayout DRC：{res.get('total', 0)} 处  " + "、".join(f"{k} × {n}" for k, n in res.items() if k != "total"))


def mismatch(text: str) -> list[str]:
    """从 Netgen 的报告里摘出对不上的那几行：左边是从版图里认出来的，右边是网表。"""
    text = text[text.rfind("Subcircuit summary:"):]                                   # 只看最后一段：整颗芯片，前面都是单个的单元
    lines = [x.rstrip() for x in text.splitlines()]
    out = [x for x in lines if "**Mismatch**" in x]
    on = False
    for x in lines:
        if x.startswith(("NET mismatches", "DEVICE mismatches")):
            on = True
        elif x.startswith("Netlists do not match"):
            on = False
        elif on and "|" in x and not x.startswith(("Circuit 1", "---")) and x.replace("|", "").strip():
            out.append(x)
    pins = [x for x in lines if "**Mismatch**" not in x and ("no matching pin" in x or "(no pin" in x)]
    if len(out) + len(pins) > 18:                           # 一大片都对不上，多半是器件错了，逐根线看没有意义
        nums = [x for x in out if x.startswith("Number of")]
        out, pins = nums + [f"对不上的太多，其余 {len(out) + len(pins) - len(nums)} 行见报告"], []
    return [f"{a.rstrip():<38} {bar} {b.strip()}" for a, bar, b in (x.replace("sky130_fd_sc_hd__", "").partition("|") for x in out + pins)]


def run_lvs(out: Path, gds: Path | None = None, pnl: Path | None = None) -> None:
    """gds：从这份版图里提取晶体管和连线；pnl：拿来对照的网表。"""
    views = {}
    if gds:
        e = rerun("Magic.SpiceExtraction", out / "extract", {"gds": gds}, {"MAGIC_EXT_USE_GDS": True})
        views["spice"] = next(e.glob("*.spice"))
    if pnl:
        views["pnl"] = pnl
    d = rerun("Netgen.LVS", out / "lvs", views)
    rpt = d / "reports" / "lvs.netgen.rpt"
    text = rpt.read_text(errors="replace") if rpt.exists() else ""
    print(f"  LVS：{(re.findall(r'^(Final result:.*|Result:.*|Circuits match.*|Netlists do not match.*|Top level cell failed.*)$', text, re.M) or ['没有结论'])[-1]}")
    for x in (["左边：从版图里认出来的                 | 右边：网表"] if mismatch(text) else []) + mismatch(text):
        print("      " + x.rstrip())
    print(f"      报告 {rpt.relative_to(ROOT)}")


# ───────────────────────────────── 几种错误 ─────────────────────────────────
def case(name: str) -> None:
    out = OUT / name
    out.mkdir(parents=True, exist_ok=True)
    src = RUN / "final" / "gds" / "counter.gds"
    gds = out / "counter.gds"
    if name == "none":
        print("对照：版图和网表都不改")
        shutil.copyfile(src, gds)
        run_drc(gds, out)
        run_lvs(out, gds=gds)
    elif name == "drc":
        print("在空地上画四样不合规则的东西")
        add = []
        for title, layer, boxes, why in BAD:
            print(f"  {title}：{why}")
            add += [(layer or MET1, b) for b in boxes] + ([(MET2, b) for b in boxes] if layer is None else [])
        edit_gds(src, gds, "counter", add + [(VIA, BAD_VIA)])
        run_drc(gds, out)
    elif name == "open":
        print("把时钟线 clk 剪断 0.4 µm")
        edit_gds(src, gds, "counter", cut=(CUT_AT, CUT))
        run_drc(gds, out)
        run_lvs(out, gds=gds)
    elif name == "short":
        print("在 net2 和 _21_ 两根线之间加一小块金属")
        edit_gds(src, gds, "counter", [(MET2, BRIDGE)])
        run_drc(gds, out)
        run_lvs(out, gds=gds)
    elif name == "swap":
        text = next((RUN / "final" / "pnl").glob("*.v")).read_text()
        m = re.search(r"sky130_fd_sc_hd__nand2_1 (\S+)", text)
        print(f"网表里把与非门 {m[1]} 换成或非门，版图不动")
        pnl = out / "counter.pnl.v"
        pnl.write_text(text[:m.start()] + m[0].replace("nand2_1", "nor2_1") + text[m.end():])
        run_lvs(out, pnl=pnl)
    elif name == "dense":
        print("把第 3 层金属铺成一整块，占芯片的八成")
        edit_gds(src, gds, "counter", [(MET3, (2.0, 2.0, 48.0, 45.5))])
        r = subprocess.run([str(VENV / "bin" / "python"), "-B", str(ROOT / "tools" / "gds_rules.py"), "--density", str(gds)], capture_output=True, text=True)
        print("\n".join(r.stdout.splitlines()[1:]))


def antenna(run: Path) -> int:
    """计数器的线太短，没有天线问题；处理器有。流程边查边修，最后是 0 处；把修之前的那一份拿出来查，就看得到它原来的样子。"""
    from gds_report import antenna_table, main as report, table
    report(["antenna", run.parent.name, "--tag", run.name])      # 先列出流程自己每一次检查和修补；没有版图，它说一句就停
    d = next((d for d in step_dirs(run) if step_id(d) == "OpenROAD.DetailedRouting"), None)
    if d is None or not (d / "state_out.json").exists():
        sys.exit(f"{run.relative_to(ROOT)} 里没有布好线的版图，先运行 make gds D={run.parent.name}")
    st = json.loads((d / "state_out.json").read_text())
    out = rerun("OpenROAD.CheckAntennas", run.parent / "broken" / "antenna", {k: Path(v) for k, v in st.items() if k in ("odb", "def")}, run=run)
    rows = antenna_table(next(out.rglob("antenna_summary.rpt")))
    print(f"布完线、还没有修天线：{len({r[3] for r in rows})} 条线超限")
    if rows:
        print(table(["线", "引脚", "层", "比值", "上限", "超几倍"], [[r[3], r[4], r[5], r[1], r[2], r[0]] for r in rows[:8]], left=3))
    last = sorted(r for d in step_dirs(run) if step_id(d) == "OpenROAD.CheckAntennas" for r in d.rglob("antenna_summary.rpt"))
    if last:
        print(f"修完以后：{len({r[3] for r in antenna_table(last[-1])})} 条")
    return 0


def main(argv: list[str]) -> int:
    names = ("none", "drc", "open", "short", "swap", "dense")
    if argv and argv[0] == "antenna":
        design, tag = (argv[1:] + ["rv32", "run"][len(argv) - 1:])[:2]
        return antenna(BUILD / design / tag)
    if not argv or argv[0] not in (*names, "all"):
        print(__doc__)
        return 0 if not argv or argv[0] in ("-h", "--help") else 2
    if not (RUN / "final").exists():
        sys.exit("先运行：python3 tools/gds.py run counter")
    for n in names if argv[0] == "all" else argv:
        case(n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
