"""布完线的网表，还是当初那份 RTL 吗？不靠仿真，直接证明。只用标准库；证明由 Yosys 和 ABC 做（tools/netcmp.py）。

    python3 tools/gds_equiv.py counter [--tag run]       两环相扣：RTL ＝ 综合后的网表 ＝ 布完线的网表
    python3 tools/gds_equiv.py asic/tiny/bounce          也可以写一个 Tiny Tapeout 项目的目录
    python3 tools/gds_equiv.py counter --break           先把最后的网表里一个与非门换成或非门：应当证不出来，并给出反例

综合以后到签核之前，流程往网表里插了几百上千个缓冲器，换过单元的大小。它不应当改变逻辑，但“不应当”要有人查。
"""
from __future__ import annotations

import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import ROOT  # noqa: E402
from gds import need_final, BUILD  # noqa: E402
from gds_report import find  # noqa: E402
from gds_sim import sources  # noqa: E402
from netcmp import compare, prepare  # noqa: E402
from setup_gds import PDK, PDK_ROOT  # noqa: E402

LIB = PDK_ROOT / PDK / "libs.ref" / "sky130_fd_sc_hd" / "lib" / "sky130_fd_sc_hd__tt_025C_1v80.lib"
FLOP = re.compile(r"^\s*sky130_fd_sc_hd__(?:sdf|e?df|dl[rx])\w*\s+(\\\S+ |\S+)\s*\((.*?)\);", re.M | re.S)

NO_LOGIC = re.compile(r"^\s*sky130_\w+?__(?:tap|decap|fill|diode)\w*\s+(?:\\\S+ |\S+)\s*\([^;]*\);\n", re.M)


def named(src: Path, dst: Path) -> int:
    """拿掉没有逻辑的单元（阱接触、去耦电容、填充、天线二极管），再给每个触发器的输出补一个以实例名命名的别名。
    布局布线会改线的名字，不会改触发器的名字，靠它把两边配对。"""
    t = NO_LOGIC.sub("", src.read_text(encoding="utf-8"))
    alias, n = [], 0
    for m in FLOP.finditer(t):
        q = re.search(r"\.Q\s*\(\s*(\\\S+ (?:\[\d+\])?|[^)\s]+)\s*\)", m[2])
        if not q:
            continue
        n += 1
        name = "ff_" + re.sub(r"\W", "_", m[1].strip().lstrip("\\"))
        alias.append(f"  wire {name};\n  assign {name} = {q[1]};")
    i = t.rindex("endmodule")
    dst.write_text(t[:i] + "\n".join(alias) + "\n" + t[i:], encoding="utf-8")
    return n


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    design = argv[0]
    tag = argv[argv.index("--tag") + 1] if "--tag" in argv else "run"
    at = next((d for d in (Path(design), ROOT / design) if (d / "info.yaml").exists()), None)
    if at:
        from gds_tt import Project
        pj = Project(at)
        design, files, top = pj.name, pj.sources, pj.top
    else:
        need_final(design, tag)
        files, top = sources(design)
    need_final(design, tag)
    run = BUILD / design / tag
    syn = next(find(run, "Yosys.Synthesis", 0).glob("*.nl.v"))
    fin = next((run / "final" / "nl").glob("*.nl.v"))
    work = BUILD / design / "equiv" / tag
    work.parent.mkdir(parents=True, exist_ok=True)
    ok = True

    def show(title: str, res: tuple[bool, list[str]], t0: float, words: tuple = ()) -> None:
        nonlocal ok
        ok &= res[0]
        print(f"{title}：{'等价' if res[0] else '★ 不等价'}（{time.time() - t0:.0f} s）")
        for x in res[1]:
            for a, b in words:                             # netcmp 的话是说给“RTL 和网表”听的，这里两边都是网表
                x = x.replace(a, b)
            print("    " + x)
    if "--break" not in argv:
        t0 = time.time()
        gold = prepare(ROOT, " ".join(map(str, files)), work.with_name(tag + ".rtl.json"), None, top)
        gate = prepare(ROOT, str(syn), work.with_name(tag + ".syn.json"), str(LIB), top, mapped=True)
        show("RTL 和综合后的网表", compare(ROOT, work.with_name(tag + ".1"), gold, gate), t0)
    t0 = time.time()
    a, b = work.with_name(tag + ".syn.v"), work.with_name(tag + ".fin.v")
    named(syn, a)
    named(fin, b)
    if "--break" in argv:
        t = b.read_text(encoding="utf-8")
        m = re.search(r"sky130_fd_sc_hd__nand2_1 (\S+)", t)
        b.write_text(t[:m.start()] + m[0].replace("nand2_1", "nor2_1") + t[m.end():], encoding="utf-8")
        print(f"先把最后的网表里的与非门 {m[1]} 换成或非门")
    ga = prepare(ROOT, str(a), work.with_name(tag + ".syn2.json"), str(LIB), top, mapped=True)
    gb = prepare(ROOT, str(b), work.with_name(tag + ".fin.json"), str(LIB), top, mapped=True)
    show("综合后的网表和布完线的网表", compare(ROOT, work.with_name(tag + ".2"), ga, gb), t0,
         (("RTL 里 ", "综合后 "), ("网表里 ", "布完线后 "), ("：RTL 算出", "：综合后的算出"), ("网表算出", "布完线的算出"), ("只在RTL里", "只在综合后的里"), ("只在网表里", "只在布完线的里")))
    print(f"{'PASS' if ok else 'FAIL'}  {design}：" + ("布完线的网表和 RTL 是同一个电路" if ok else "两边不是同一个电路"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
