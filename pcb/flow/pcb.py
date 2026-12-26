#!/usr/bin/env python3
"""电路板这一步：网表 -> 摆放 -> 布线 -> 铺铜 -> DRC -> 生产文件 -> 图。先运行 sch.py。

    pcb.py count4                    全做一遍，结果在 build/count4/
    pcb.py count4 --only route,drc   只做其中几步
    pcb.py count4 --only route --from-out     用 out/count4/board.json 布线，不需要 KiCad

    place    摆放器件，写出 board.json              KiCad
    route    布线，写出 routes.json                 只用 Python
    finish   加上线、过孔、铺铜、丝印               KiCad
    drc      KiCad 的设计规则检查，和原理图对照     KiCad
    fab      给工厂的文件：Gerber、钻孔、贴片坐标、网表、统计
    layers   每一层单独画一张 SVG，再叠成正面和反面的样子
    pics     3D 模型（GLB、STEP）、正反面的图、渲染图
"""
import json
import sys
import time
from pathlib import Path

from lib import board, bom, check, drc, faces, kicad, router, stack, walls
from lib.kicad import cli, must, py

HERE = Path(__file__).resolve().parent


def step_place(b, a) -> None:
    print(must(py(HERE / "kipcb.py", "place", a.board, b.BUILD), "摆放"))


def step_route(b, a) -> None:
    src = b.OUT if a.from_out else b.BUILD
    t0 = time.time()
    d = json.loads((src / "board.json").read_text(encoding="utf-8"))
    w = walls.Walls(d, board.rules(b), b.PATTERNS, b.PLANES, b.VIAS, b.WIRES, b.GRID)
    r = router.Router(w, b.HURRY)
    print(f"布线：{w.W} x {w.H} x 2 个格点，{len(r.nets)} 个网络；描地图用了 {time.time() - t0:.1f} s")
    done = r.run(a.rounds)
    res = r.result()
    b.BUILD.mkdir(parents=True, exist_ok=True)
    text = json.dumps(res, ensure_ascii=False, indent=0)
    (b.BUILD / "routes.json").write_text(text + "\n", encoding="utf-8")
    bad = drc.judge(d, res, board.rules(b), b.PATTERNS, b.PLANES)          # 自己的检查，不需要 KiCad
    print("\n".join("  " + t for t in bad[:8]), end="\n" if bad else "")
    mm = sum(router.lengths(res).values())
    ok = done and not bad
    print(f"{'PASS' if ok else 'FAIL'}  {b.NAME} 布线：{len(res['tracks'])} 段线，{mm:.0f} mm，"
          f"{len(res['vias'])} 个过孔，{time.time() - t0:.1f} s；间距和连通检查报了 {len(bad)} 处")
    if not ok:
        sys.exit(1)


def step_finish(b, a) -> None:
    must(py(HERE / "kipcb.py", "place", a.board, b.BUILD), "摆放")            # 从没有线的板重新开始
    print(must(py(HERE / "kipcb.py", "finish", a.board, b.BUILD), "收尾"))


def step_drc(b, _) -> None:
    r = check.board(b.BUILD / f"{b.NAME}.kicad_pcb")
    seen: dict = {}
    for level, kind, text in (v for g in r.values() for v in g):
        seen[level, kind] = seen.get((level, kind), 0) + 1
        if seen[level, kind] <= 4:                             # 同一种毛病只举几个例子
            print(f"  DRC {level} {kind}：{text}")
    for (level, kind), k in sorted(seen.items()):
        print(f"  {k:4} 条 {level} {kind}")
    for rule, why in b.IGNORE.items():
        print(f"  不查 {rule}：{why}")
    print(f"{'FAIL' if seen else 'PASS'}  {b.NAME} 的 DRC：违反规则 {len(r['violations'])} 条，"
          f"没有连上 {len(r['unconnected_items'])} 处，和原理图不一致 {len(r['schematic_parity'])} 处")
    if seen:
        sys.exit(1)


def step_fab(b, _) -> None:
    f, pcb, n = b.BUILD / "fab", b.BUILD / f"{b.NAME}.kicad_pcb", b.NAME
    f.mkdir(exist_ok=True)
    for old in f.iterdir():
        old.unlink()
    layers = ",".join([*stack.names(b.LAYERS), "F.Paste", "B.Paste", "F.SilkS", "B.SilkS",
                       "F.Mask", "B.Mask", "Edge.Cuts"])
    must(cli("pcb", "export", "gerbers", "--layers", layers, "--use-drill-file-origin",
             "-o", f"{f}/", pcb), "Gerber")
    must(cli("pcb", "export", "drill", "--format", "excellon", "--drill-origin", "plot",
             "--excellon-separate-th", "-o", f"{f}/", pcb), "钻孔")
    must(cli("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both",
             "--use-drill-file-origin", "-o", f / f"{n}-pos.csv", pcb), "贴片坐标")
    must(cli("pcb", "export", "ipcd356", "-o", f / f"{n}.d356", pcb), "IPC-D-356 网表")
    must(cli("pcb", "export", "stats", "-o", f / f"{n}-stats.txt", pcb), "统计")
    d, r = (json.loads((b.BUILD / x).read_text(encoding="utf-8")) for x in ("board.json",
                                                                            "routes.json"))
    if b.PARTS:                                                # 写了 parts.csv 的板才有采购清单
        rows = bom.collect(b.PARTS, b.BUILD / f"{n}.net")
        bom.write(rows, f / f"{n}-bom.csv")
        (f / f"{n}-order.txt").write_text(bom.order_note(b, r, d["holes"]), encoding="utf-8")
        print(f"采购清单：{len(rows)} 种，{sum(q['只数'] for q in rows)} 只，{bom.cost(rows):.2f} 美元")
    print("生产文件：", "，".join(sorted(p.name for p in f.iterdir())))


def svg(pcb, out, layers, *more):
    """画布就是板子的外框，1 个单位 = 1 mm，左上角是原点。"""
    return cli("pcb", "export", "svg", "--layers", layers, "--mode-single", "--page-size-mode", "2",
               "--exclude-drawing-sheet", *more, "-o", out, pcb)


def step_layers(b, _) -> None:
    d, pcb = b.BUILD / "layers", b.BUILD / f"{b.NAME}.kicad_pcb"
    d.mkdir(exist_ok=True)
    names = [*stack.names(b.LAYERS), "F.Mask", "B.Mask", "F.Silkscreen", "Edge.Cuts"]
    for name in names:
        must(svg(pcb, d / f"{name.replace('.', '_')}.svg", name, "--black-and-white"), name)
    holes = json.loads((b.BUILD / "board.json").read_text(encoding="utf-8"))["holes"]
    for side, name in (("F", "front"), ("B", "back")):
        (b.BUILD / f"{name}.svg").write_text(faces.draw(b, d, holes, side), encoding="utf-8")
    print("单层的图：", " ".join(names), "；正反面：front.svg back.svg")


def step_pics(b, _) -> None:
    p, pcb, n = b.BUILD / "pics", b.BUILD / f"{b.NAME}.kicad_pcb", b.NAME
    p.mkdir(exist_ok=True)
    skin = ("--include-tracks", "--include-pads", "--include-zones", "--include-silkscreen",
            "--include-soldermask")
    must(cli("pcb", "export", "glb", "--subst-models", *skin, "-f",
             "-o", p / f"{n}.glb", pcb), "GLB")
    must(cli("pcb", "export", "glb", "--no-components", *skin, "--include-inner-copper", "-f",
             "-o", p / f"{n}_layers.glb", pcb), "分层的 GLB")
    must(cli("pcb", "export", "step", "--subst-models", "-f", "-o", p / f"{n}.step", pcb), "STEP")
    for side in "FB":
        seen = f"{side}.Cu,{side}.Mask,{side}.SilkS,Edge.Cuts"
        must(svg(pcb, p / f"{n}_{side}.svg", seen), "SVG")
    must(cli("pcb", "render", "--quality", "high", "--perspective", "--rotate", "-35,0,20",
             "--zoom", "0.9", "-w", "1600", "-h", "1000", "--background", "opaque",
             "-o", p / f"{n}.png", pcb), "渲染")
    print("图：", "，".join(sorted(q.name for q in p.iterdir())))


STEPS = {"place": step_place, "route": step_route, "finish": step_finish, "drc": step_drc,
         "fab": step_fab, "layers": step_layers, "pics": step_pics}


def main() -> None:
    ap = board.parser(__doc__)
    ap.add_argument("board")
    ap.add_argument("--only", default=",".join(STEPS), help="只做这几步，逗号隔开")
    ap.add_argument("--from-out", action="store_true", help="布线用 out/ 里的 board.json")
    ap.add_argument("--rounds", type=int, default=150, help="布线最多谈判几轮")
    a = ap.parse_args()
    b = board.load(a.board)
    todo = a.only.split(",")
    unknown = [s for s in todo if s not in STEPS]
    if unknown:
        ap.error(f"没有这样的步骤：{' '.join(unknown)}")
    sys.stdout.reconfigure(line_buffering=True)                # 布线要几十秒：做完一轮就看得到一行
    if todo != ["route"]:
        kicad.need("做电路板")
    clock = b.BUILD / "times.json"                             # 每一步用了多久，publish.py 会收走
    times = json.loads(clock.read_text(encoding="utf-8")) if clock.exists() else {}
    for s in todo:
        t0 = time.time()
        STEPS[s](b, a)
        times[s] = round(time.time() - t0, 1)
        clock.write_text(json.dumps(times, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
