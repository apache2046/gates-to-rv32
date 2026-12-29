"""网表从哪里来：换着配方综合。名字里写明是哪份 RTL、哪种配方，没有做过的当场综合，返回 .v 的路径。

    path("ll_a1_icg")               原来的 RTL，LibreLane 的 AREA 1 策略，加自动时钟门控
    path("my_speed_3000_ks_icg")    原来的 RTL，tools/asic.py 的 speed 配方，目标 3000 ps，加法器换成 Kogge-Stone
    path("rtl:ll_a1")               改过的 RTL（asic/hand/soc/rtl/）；冒号前面是目录名，那里没有的文件用原来的
    path("rtl+rf+alu:ll_a1")        再把寄存器堆、ALU 换成邻章一个单元一个单元搭的网表：综合时是黑盒子，综合完接进来
    path("soc/rtl2+rf+alu:ll_a1")   整台小计算机（asic/gds/designs/soc）：核照冒号前面的，外面加装程序的口、地址译码，SRAM 宏是黑盒子
    path("ll_a1_icg_g4")            最后加 _g4：门控单元全部换成最大号。时钟树只种到门控单元为止的时候，它们要自己带一整组触发器，工具又不会去改时钟上的单元
    path("ll_a2_icg_nw")            综合时不许用 a22oi 和 a222oi
    path("ll_a2_nf")                再动一个综合的开关，见 SWITCH
    path("rtl_tool:amap5")          不重新组织逻辑，照写好的式子为面积映射（AMAP）；LibreLane 的几种策略都先把逻辑打散重拼
    path("rtl2+rf+sb:ll_a1")        接进来以后，每根写脉冲后面再加一个大缓冲器：存储由工具摆的时候要
    path("rtl2+rf+alu:ll_a1_pol")   工具综合完的那部分，再用 asic/hand/structure 的 polish 打磨一遍
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "asic/hand/lib"), str(ROOT / "tools"), str(HERE)]
import cellnet as C  # noqa: E402
import cpu  # noqa: E402
import judge as J  # noqa: E402
import tool  # noqa: E402

DIR = HERE / "build" / "nets"
LL = ["a0", "a1", "a2", "a3", "d0", "d1", "d2", "d3", "d4"]
SWITCH = {"nw": "EXTRA_EXCLUDED_CELLS=sky130_fd_sc_hd__a22oi_*,sky130_fd_sc_hd__a222oi_*,", "nf": "SYNTH_ABC_AREA_USE_NF=true", "mfs3": "SYNTH_ABC_USE_MFS3=true", "size": "SYNTH_SIZING=true", "buf": "SYNTH_ABC_BUFFERING=true",
          "fa": "SYNTH_ADDER_TYPE=FA", "rca": "SYNTH_ADDER_TYPE=RCA", "csa": "SYNTH_ADDER_TYPE=CSA", "noshare": "SYNTH_SHARE_RESOURCES=false", "legacy": "SYNTH_ABC_LEGACY_REWRITE=true", "dff": "SYNTH_ABC_DFF=true"}
AMAP = {"amap5": "strash; amap -m -Q 0.1 -F 20 -A 20 -C 5000; topo; buffer -N 10; upsize; dnsize; stime -p", "amap9": "strash; amap -m -F 200 -A 200 -C 5000; topo; stime -p"}
ADDERS = [None, "sklansky", "ks", "han-carlson"]
TOP = "asic/gds/designs/rv32/rv32_top.sv"


def part_rf() -> dict:
    sys.path.insert(0, str(ROOT / "asic/hand/place"))
    import rf
    return rf.build("aoi", "oai", "low", din="")[0]             # 邻章在写数据前面放了 32 个延迟单元，防新数据抢在写脉冲关掉以前到；这里改让时钟树来保证（hand.py 的 rf_sdc 会查）


def part_block() -> dict:
    """寄存器堆单独交给工具，布完线的那一块（邻章 rf_tool.py 做的）：连它自己插的缓冲器一起接进来。"""
    import gzip
    f = DIR / "tool_rf.v"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(gzip.decompress((HERE / "data/nets/tool_rf.v.gz").read_bytes()))
    m = C.read(f, "rf_low")
    m["cells"] = {re.sub(r"[\[\]]", "_", i): c for i, c in m["cells"].items()}
    m["ports"] = {k: v for k, v in m["ports"].items() if k not in ("VPWR", "VGND")}
    return {**m, "top": "rf_hand"}


def part_alu() -> dict:
    sys.path.insert(0, str(ROOT / "asic/hand/gate"))
    import alu_hand
    import prefix
    m = alu_hand.alu(prefix.named(ALU_TREE, 32))
    ok, msg = J.prove(m, ["cpu/common/alu_pkg.sv", "cpu/common/alu.sv"], "alu")          # 别人给的部件，接进来以前先证明一次
    if not ok:
        raise RuntimeError(f"ALU 的网表和 RTL 不等价：{msg}")
    return {**m, "top": "alu_cells"}


ALU_TREE = "bk"                                                # 加法器的进位树。行波进位最小，可是 ss 下要 16 ns；Brent-Kung 只多 183 µm²，快一倍
PARTS = {"rf": ("regfile.sv", "regfile_hand.sv", part_rf), "alu": ("alu.sv", "alu_hand.sv", part_alu),
         "rft": ("regfile.sv", "regfile_hand.sv", part_block),                           # 寄存器堆单独交给工具做成一块
         "ord": ("regfile.sv", "regfile_order.sv", None),                                # 寄存器堆写成 RTL，次序用点名的单元留住
         "sb": ("", "", None),                                                           # 每根写脉冲后面加一个大缓冲器，见 strobe_buffers
         "cnt": ("count_seg.sv", "count_seg_sky130.sv", None)}                       # 计数器：RTL 里直接点名单元，没有网表要接


def sources(where: str) -> list[Path]:
    """一颗核的全部源文件。门控单元换成库里真的那一个，手工搭的部件换成黑盒子。"""
    soc, where = where.startswith("soc/"), where.removeprefix("soc/")
    where, *parts = where.split("+")
    out = cpu.files(HERE / where) if where else cpu.files(HERE / "没有这个目录")
    out = [ROOT / "asic/cells/icg_sky130.sv" if p.name == "icg.sv" else p for p in out]
    for q in parts:
        old, new, _ = PARTS[q]
        out = [HERE / "cells" / new if p.name == old else p for p in out]
    top = HERE / where / "rv32_top.sv"
    return [*out, top if where and top.exists() else ROOT / TOP] + ([ROOT / "asic/gds/designs/soc/sram_stub.v", next(d / "soc_top.sv" for d in (HERE / (where or "没有"), ROOT / "asic/gds/designs/soc") if (d / "soc_top.sv").exists())] if soc else [])


def top_of(name: str) -> str:
    return "soc_top" if name.startswith("soc/") else "rv32_top"


def join(name: str, core: Path, parts: list[str]) -> Path:
    """把部件的网表接进核里，打平成一份。"""
    f = DIR / f"{name.replace(':', '-').replace('/', '-')}.v"
    f.parent.mkdir(parents=True, exist_ok=True)
    text = [core.read_text(encoding="utf-8")]
    for q in parts:
        if PARTS[q][2]:
            text.append(C.write(PARTS[q][2](), f.with_name(f.stem + f".{q}.v")).read_text(encoding="utf-8"))
    f.write_text("\n".join(text), encoding="utf-8")
    m = C.read(f, top_of(name))
    if "ord" in parts:                                                                     # 实例改叫邻章那份网表里的名字：约束、证明、拔存储门都照名字找，一处也不用改
        n = len(m["cells"])
        m["cells"] = {renamed(i): c for i, c in m["cells"].items()}
        assert len(m["cells"]) == n
    if "sb" in parts:
        strobe_buffers(m)
    m["cells"] = {re.sub(r"[\[\]]", "_", i): c for i, c in m["cells"].items()}             # 实例名里的方括号在各个工具里要不要加反斜杠，说法不一：干脆不用
    return C.write(m, f)


def strobe_buffers(m: dict) -> None:
    """每根写脉冲后面跟一个 buf_8，叫 s_w*。写脉冲是时钟来的线，工具修边沿的时候从来不碰它；工具又把存储摆散了，
    一个 and2_4 带着 64 只脚和三百多 µm 的线，最慢的 corner 里边沿要 1.5 ns。整整齐齐的阵列线短，用不着它。"""
    top = max(b for c in m["cells"].values() for v in c["connections"].values() for b in v if isinstance(b, int))
    gates = [i for i in m["cells"] if re.search(r"\.rf\.g_w\d+$", i)]
    new = {}
    for i in gates:
        top += 1
        x = m["cells"][i]["connections"]["X"][0]
        new[x] = top
    for c in m["cells"].values():
        for q, b in c["connections"].items():
            if q != "X" and b and b[0] in new:
                c["connections"][q] = [new[b[0]]]
    for i in gates:
        x = m["cells"][i]["connections"]["X"][0]
        m["cells"][i.replace(".g_w", ".s_w")] = {"type": "sky130_fd_sc_hd__buf_8", "connections": {"A": [x], "X": [new[x]]}}
    assert len(gates) == 31


ORDER = [(r"g_word\[(\d+)\]\.g_bit\[(\d+)\]\.u_([nq])$", lambda k: f"rf.{k[3]}_w{k[1]}_b{k[2]}"), (r"g_word\[(\d+)\]\.u_g$", lambda k: f"rf.g_w{k[1]}"),
         (r"g_grp\[(\d+)\]\.u_g$", lambda k: f"rf.grp_k{int(k[1]) + 1}")]


def renamed(i: str) -> str:
    for r, f in ORDER:
        i = re.sub(r, f, i)
    return i


OUTS = {"rf_hand": ("rdata1", "rdata2"), "alu_cells": ("y",)}  # 黑盒子的输出


def polished(core: Path, f: Path, count: int = 10000) -> Path:
    """黑盒子先拿掉，它们的脚变成端口；打磨、证明等价；再放回去。"""
    if f.exists() and f.stat().st_mtime > core.stat().st_mtime:
        return f
    sys.path.insert(0, str(ROOT / "asic/hand/structure"))
    import polish
    m = C.read(core, "rv32_top")
    boxes = {i: c for i, c in m["cells"].items() if c["type"] in OUTS}
    ports = dict(m["ports"])
    for i, c in boxes.items():
        for q, b in c["connections"].items():
            ports[f"{c['type']}__{q}"] = {"direction": "input" if q in OUTS[c["type"]] else "output", "bits": b}
    crit = json.loads((HERE / "critical.json").read_text(encoding="utf-8"))["cells"]           # 只管面积的打磨会把慢的路弄得更慢：余量小的单元不许它碰
    r = polish.blocks({**m, "ports": ports, "cells": {i: c for i, c in m["cells"].items() if i not in boxes}}, 0, count=count, keep=crit)
    for i, c in boxes.items():
        r["cells"][i] = {"type": c["type"], "connections": {q: r["ports"][f"{c['type']}__{q}"]["bits"] for q in c["connections"]}}
    r["ports"] = {k: v for k, v in r["ports"].items() if k in m["ports"]}
    r["netnames"] = {k: v for k, v in r["netnames"].items() if "__" not in k}
    f.parent.mkdir(parents=True, exist_ok=True)
    return C.write(r, f)


def path(name: str, fresh: bool = False) -> Path:
    if name.endswith("_g4"):
        a, f = path(name[:-3], fresh), DIR / f"{name.replace(':', '-').replace('/', '-')}.v"
        if not f.exists() or f.stat().st_mtime < a.stat().st_mtime:
            f.parent.mkdir(parents=True, exist_ok=True)
            t, n = re.subn(r"sky130_fd_sc_hd__dlclkp_[12]\b", "sky130_fd_sc_hd__dlclkp_4", a.read_text(encoding="utf-8"))
            if not n:
                raise RuntimeError(f"{name}：网表里没有门控单元可换")
            f.write_text(t, encoding="utf-8")
        return f
    where, _, how = name.rpartition(":")
    if "+" in where and how.endswith("_pol"):
        f = DIR / f"{name.replace(':', '-').replace('/', '-')}.v"
        core = polished(_path(name[:-4], fresh), f.with_name(f.stem + ".core.v"))
        if f.exists() and not fresh and f.stat().st_mtime > max(core.stat().st_mtime, Path(__file__).stat().st_mtime):
            return f
        return join(name, core, where.split("+")[1:])
    if "+" in where:
        f = DIR / f"{name.replace(':', '-').replace('/', '-')}.v"
        need = [*sources(where), Path(__file__)] + ([HERE / "data/nets/tool_rf.v.gz"] if "rft" in where.split("+") else [])    # 那一块换了，接好的网表也要重做
        if f.exists() and not fresh and f.stat().st_mtime > max(p.stat().st_mtime for p in need):
            return f
        return join(name, _path(name.replace("+sb", ""), fresh), where.split("+")[1:])
    return _path(name, fresh)


def _path(name: str, fresh: bool = False) -> Path:
    where, _, how = name.rpartition(":")
    more = []                                                  # nw：综合时不许用 a22oi、a222oi，脚太挤，布线在它们旁边接不出来
    while how.rpartition("_")[2] in SWITCH and how.startswith("ll_"):
        how, _, s = how.rpartition("_")
        more.append(s)
    icg = how.endswith("_icg")
    k = how[:-4] if icg else how
    src = sources(where)
    if k.startswith("ll_"):
        tag = ("icg_" if icg else "syn_") + k[3:]
        if where or more:
            tag = f"{where or 'orig'}_{tag}{''.join('_' + s for s in more)}".replace("/", "-")
            strategy = {"a": "AREA ", "d": "DELAY "}[k[3]] + k[4:]
            tool.SETS[tag] = [f"SYNTH_STRATEGY={strategy}", *(["DESIGN_NAME=soc_top"] if name.startswith("soc/") else []), *(tool.ICG if icg else []), *(SWITCH[s] for s in more), "RUN_LINTER=false", "VERILOG_FILES=" + ",".join(map(str, src)) + ","]
        run = tool.gds.BUILD / "core" / tag
        hit = sorted(run.glob(f"*-yosys-synthesis/{top_of(name)}.nl.v"))
        new = max(p.stat().st_mtime for p in src)
        if fresh or not hit or (where and hit[0].stat().st_mtime < new):
            tool.synth(tag)
            hit = sorted(run.glob(f"*-yosys-synthesis/{top_of(name)}.nl.v"))
            if not hit:
                raise RuntimeError(f"综合没有做成，看 build/core/{tag}.log")
        return hit[0]
    f = DIR / f"{name.replace(':', '-').replace('/', '-')}.v"
    if fresh or not f.exists() or f.stat().st_mtime < max(p.stat().st_mtime for p in src):
        old = J.keep_structure
        if k in AMAP:
            recipe, target, adder = "keep", 1000, []
            J.keep_structure = lambda *_: AMAP[k].replace("; ", "\n") + "\n"
        else:
            _, recipe, target, *adder = k.split("_")
        try:
            m = J.tool(f"soc_{where.replace('/', '-') or 'core'}{'_' + k if k in AMAP else ''}", [str(p.relative_to(ROOT)) for p in src], "rv32_top", recipe, int(target), adder[0] if adder else None, icg=icg)
        finally:
            J.keep_structure = old
        C.write(m, f)
    return f


def stats(name: str) -> dict:
    import flow
    p = path(name)
    return flow.count_cells(p.parent, p.name)


if __name__ == "__main__":
    for n in sys.argv[1:]:
        s = stats(n)
        print(f"{n:<28}{s['cells']:>7}{s['area']:>9,} µm²，触发器、锁存器、门控单元 {s['ff']:,}，缓冲器 {s['buf']:,}", flush=True)
