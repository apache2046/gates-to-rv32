#!/usr/bin/env python3
"""第二个规则检查：工艺库给 KLayout 写的两份规则文件。Magic 读 GDS 时不看 npc 这一层，这里看。要装全套工艺库。

    python3 klay.py [单元名 …]              自己的单元，不写就查全部；再拿六个库里的单元做对照
    python3 klay.py --block 版图名 …         一整块布完线的版图（签核时 signoff.py 写出来的 GDS）
    python3 klay.py --raw 版图名              Magic 写出来的 GDS 原样拿来比：和 KLayout 自己拼的一份差在哪里，规则文件报不报；删掉它在顶层补的图形，再比一次
    python3 klay.py --edges                 库里全部单元：npc 要么画到边，要么离边至少 0.27，有几个不是这样
    python3 klay.py --old                   把 npc 照第一版那样画错，每个单元都应当查得出来

规则文件是 Ruby 写的，由 asic/pdk/deck.py 翻成 Python，用 klayout 这个包去算。
flow 是流程用的 sky130A_mr.drc；menu 是 KLayout 菜单里的 sky130A.lydrc，把晶体管那几层也打开。
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = HERE / "build" / "klay"
if str(HERE.parent / "lib") not in sys.path:
    sys.path.append(str(HERE.parent / "lib"))
CONTROL = [f"sky130_fd_sc_hd__{n}" for n in ("nand2_1", "a22oi_1", "o211ai_1", "fa_1", "dlxtp_1", "einvn_1")]


def kit():
    import decks                                                        # 跑规则文件的那一段是大家共用的，见 ../lib/decks.py
    return decks.kit()


def have() -> bool:
    k = kit()
    return k.have("klayout")


def split(src: Path, names: list[str], more: list[Path] = ()) -> dict[str, Path]:
    """一个文件里的几个单元，各存成一个文件：规则文件只认一个顶层。more：src 里引用到的单元，图形在这几个文件里。"""
    d = WORK / src.stem
    d.mkdir(parents=True, exist_ok=True)
    kit().tool(["python", "-B", str(Path(__file__).resolve()), "--split", ",".join(map(str, [*more, src])), str(d), *names], cwd=WORK)
    return {n: d / f"{n}.gds" for n in names}


def contacts(gds: Path) -> tuple[int, int]:
    """不靠规则文件，自己数：（有源区上的接触孔, 其中被 npc 盖住的）。"""
    t = kit().tool(["python", "-B", str(Path(__file__).resolve()), "--count", str(gds)], cwd=WORK, timeout=3600)
    a, b = t[t.rindex("COUNT ") + 6:].split()
    return int(a), int(b)


def errors(gds: Path) -> list[str]:
    """两份规则文件和自己数的合在一起：一张错误的单子，空的就是合格。"""
    import decks
    n, hit = contacts(gds)
    return decks.errors(gds) + ([f"有源区上 {n} 个接触孔，{hit} 个被 npc 盖住"] if hit else [])


def show(name: str, gds: Path, quiet: bool = False) -> bool:
    import decks
    bad, (n, hit) = decks.errors(gds), contacts(gds)
    if not quiet or bad or hit:
        print(f"{'PASS' if not bad and not hit else 'FAIL'}  {name}：" + "，".join(f"{k} {sum(k in x for x in bad)} 条有错" for k in decks.DECKS.values()) + f"；有源区上 {n} 个接触孔，被 npc 盖住 {hit} 个", flush=True)
        for x in bad:
            print("      " + x)
    return not bad and not hit


def cells_gds(old: bool = False) -> tuple[Path, list[str]]:
    """自己的单元，从 layouts/ 现写一份 GDS，不用 out/ 里的：查的一定是现在的图形。"""
    import cells
    import stick
    import views
    names = [n for n in cells.CELLS if (cells.LAYOUTS / f"{n}.txt").exists()]
    stick.OLD_NPC = old
    d = WORK / ("old" if old else "now")
    views.save([cells.load(n) for n in names], d, "hand")
    stick.OLD_NPC = False
    return d / "hand.gds", names


def raw(name: str) -> int:
    """在一份拷贝上做，签核过的版图不动。"""
    import shutil
    import own
    import decks
    import signoff
    d, ref = WORK / "raw" / name, own.pnr.ref()
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    for f in ("run.tcl", "out.def", "out.v", "pg.v"):
        shutil.copyfile(own.pnr.OUT / name / f, d / f)
    cells = [ref / "gds/sky130_fd_sc_hd.gds", own.OUT / "hand.gds"]
    lefs = [next((ref / "techlef").glob("*__nom.tlef")), *sorted((ref / "lef").glob("*.lef"))]
    layers = next((own.pnr.pdk() / "libs.tech/klayout").rglob("sky130A.map"))
    plain, seen = decks.plain, []

    def look(gds: Path, when: str) -> None:
        other, bad = decks.witness(gds, d / "out.def", lefs, cells, layers), decks.errors(gds)
        seen.append((sum(v[0] for v in other.values()), len(bad)))
        print(f"{name}，{when}：和 KLayout 自己拼的一份比，{sum(v[0] for v in other.values())} 处不一样" + (f"（层号：处数 {'，'.join(f'{k}：{v[0]}' for k, v in other.items())}）" if other else "") + f"；规则文件报 {len(bad)} 条")
        for x in bad:
            print("      " + x)

    def both(gds: Path) -> int:
        look(gds, "Magic 写出来的原样")
        n = plain(gds)
        look(gds, f"删掉顶层 Magic 补的 {n} 个图形")
        return n
    decks.plain = both
    try:
        r = signoff.check(str(d), more_gds=[own.OUT / "hand.gds"], more_spice=[own.OUT / "hand.spice"])
    finally:
        decks.plain = plain
    good = seen[1] == (0, 0) and r["drc"] == 0 and r["lvs"]
    print(f"{'PASS' if good else 'FAIL'}  删过以后，Magic {r['magic']} 处、KLayout {len(r['klayout'])} 条，版图和网表{'一致' if r['lvs'] else '不一致'}")
    return not good


def main(argv: list[str]) -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    if argv[:1] == ["--block"]:
        import own
        bad = 0
        for n in argv[1:]:
            d = own.pnr.OUT / n
            gds = [f for f in d.glob("*.gds")]
            if len(gds) != 1:
                sys.exit(f"{n} 里应当正好有一份 GDS，先签核：python3 rf_array.py sign {n}")
            bad += not show(n, gds[0])
        return bool(bad)
    if argv[:1] == ["--raw"]:
        return raw(argv[1])
    if argv[:1] == ["--edges"]:
        print(kit().tool(["python", "-B", str(Path(__file__).resolve()), "--edges-in", str(kit().FULL / "libs.ref/sky130_fd_sc_hd/gds/sky130_fd_sc_hd.gds")], cwd=WORK).strip().split("\n")[-1])
        return 0
    old = argv[:1] == ["--old"]
    gds, names = cells_gds(old)
    names = [n for n in names if not (argv and not old) or n in argv]
    files = split(gds, names)
    if not old:
        lib = kit().FULL / "libs.ref/sky130_fd_sc_hd/gds/sky130_fd_sc_hd.gds"
        clean = [show(n, f, quiet=True) for n, f in split(lib, CONTROL).items()]
        print(f"{'PASS' if all(clean) else 'FAIL'}  对照：库里的 {len(clean)} 个单元，{sum(clean)} 个一处也没有报")
        if not all(clean):
            return 1
    good = [show(n, f) for n, f in files.items()]
    if old:
        print(f"{'FAIL' if any(good) else 'PASS'}  故意照第一版画错的 {len(good)} 个单元，查出来 {len(good) - sum(good)} 个")
        return int(any(good))
    return int(not all(good))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--split"]:
        import klayout.db as kdb
        a = kdb.Layout()
        for f in sys.argv[2].split(","):
            a.read(f)
        for n in sys.argv[4:]:
            b = kdb.Layout()
            b.dbu = a.dbu
            c = b.create_cell(n)
            c.copy_tree(a.cell(n))
            c.flatten(True)
            b.write(str(Path(sys.argv[3]) / f"{n}.gds"))
    elif sys.argv[1:2] == ["--edges-in"]:
        import klayout.db as kdb
        ly, odd, n = kdb.Layout(), [], 0
        ly.read(sys.argv[2])
        for c in ly.each_cell():
            npc = kdb.Region(c.begin_shapes_rec(ly.layer(95, 20))).merged()
            w = kdb.Region(c.begin_shapes_rec(ly.layer(68, 20))).bbox().right
            if npc.is_empty() or not c.name.startswith("sky130_fd_sc_hd__"):
                continue
            n += 1
            for x0, x1, e in ((0, 270, 0), (w - 270, w, w - 5)):                      # 离边 270 以内的 npc，同一高度上都应当一直画到边
                strip = lambda a, b: npc & kdb.Region(kdb.Box(a, -500, b, 3300))
                reach = kdb.Region([kdb.Box(x0, p.bbox().bottom, x1, p.bbox().top) for p in strip(e, e + 5).merged().each()])
                if not (strip(x0, x1) - reach).is_empty():
                    odd.append(c.name[17:])
        print(f"PASS  库里有 npc 的单元 {n} 个，{n - len(set(odd))} 个要么画到边，要么离边至少 0.27；例外：{'、'.join(sorted(set(odd)))}")
    elif sys.argv[1:2] == ["--count"]:
        import klayout.db as kdb
        ly = kdb.Layout()
        ly.read(sys.argv[2])
        lay = lambda a, b: kdb.Region(ly.top_cell().begin_shapes_rec(ly.layer(a, b))).merged()
        npc, cut, diff, poly = lay(95, 20), lay(66, 44), lay(65, 20), lay(66, 20)
        on = cut.interacting(diff) - cut.interacting(poly)
        print("COUNT", on.count(), on.interacting(npc).count())
    else:
        sys.exit(main(sys.argv[1:]))
