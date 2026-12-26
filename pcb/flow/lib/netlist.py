"""读 KiCad 从原理图导出的网表，并且和描述里的意图逐只引脚对照。"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .sexp import kid, kids, loads, val


@dataclass
class Comp:
    """一个器件。"""
    ref: str                                                        # 位号：U1、R3
    value: str
    footprint: str
    lib_id: str
    path: str                                                       # 它在图纸里的编号，电路板靠它认人
    fields: dict = field(default_factory=dict)
    pins: dict = field(default_factory=dict)                        # 引脚号 -> (名字, 类型)


def export(sch: Path, out: Path) -> Path:
    from .kicad import cli, must                                    # 读网表用不着 KiCad，导出才要
    must(cli("sch", "export", "netlist", "--format", "kicadsexpr", "-o", out, sch), "导出网表")
    return out


def read(f: Path) -> tuple[dict[str, Comp], dict[str, set[str]]]:
    """({位号: 器件}, {网络名: {"U1.3", …}})"""
    n = loads(Path(f).read_text(encoding="utf-8"))
    libs = {}
    for p in kids(kid(n, "libparts", []), "libpart"):
        libs[f"{val(p, 'lib')}:{val(p, 'part')}"] = {
            val(q, "num"): (val(q, "name"), val(q, "type"))
            for q in kids(kid(p, "pins", []), "pin")}
    comps = {}
    for c in kids(kid(n, "components"), "comp"):
        src = kid(c, "libsource")
        lib_id = f"{val(src, 'lib')}:{val(src, 'part')}"
        sheet = val(kid(c, "sheetpath", []), "tstamps", "/")
        fields = {"Datasheet": val(c, "datasheet"), "Description": val(c, "description")}
        for x in kids(kid(c, "fields", []), "field"):               # (field (name "MPN") "W25Q…")
            fields[val(x, "name")] = x[-1] if not isinstance(x[-1], list) else ""
        ref = val(c, "ref")
        comps[ref] = Comp(ref, val(c, "value"), val(c, "footprint"), lib_id,
                          sheet + kid(c, "tstamps")[1], fields, libs.get(lib_id, {}))
    nets = {val(x, "name"): {f"{val(q, 'ref')}.{val(q, 'pin')}" for q in kids(x, "node")}
            for x in kids(kid(n, "nets"), "net")}
    return comps, nets


def plain(name: str) -> str:
    """图上写的网络名，在网表里前面多一个图纸路径：/CLK。电源网络没有。"""
    return name.rsplit("/", 1)[-1] if name.startswith("/") else name


def compare(intent: dict[str, set[str]], real: dict[str, set[str]]) -> list[str]:
    """意图和图纸不一样的地方，一条一句。

    没有写名字的线，KiCad 自己起名 Net-(R1-Pad2)：不管叫什么，只看它连着的引脚对不对。
    """
    where = {pin: net for net, pins in real.items() for pin in pins}
    bad = []
    for net, pins in sorted(intent.items()):
        got = {where.get(p) for p in pins}
        if len(got) > 1:
            pieces = []
            for g in sorted(got, key=str):
                mine = " ".join(sorted(p for p in pins if where.get(p) == g))
                pieces.append(f"{plain(g) if g else '没有接'}：{mine}")
            bad.append(f"{net} 应当是一个网络，图上断成 {len(got)} 块：{'；'.join(pieces)}")
            continue
        name = got.pop()
        if name is None or name.startswith("unconnected-") and len(pins) > 1:
            bad.append(f"{net}：图上没有接")
            continue
        if plain(name) != net and not name.startswith("Net-("):
            bad.append(f"{net}（{' '.join(sorted(pins))}）在图上叫 {plain(name)}")
        extra = real[name] - pins
        if extra:
            bad.append(f"{net}：图上还接着 {' '.join(sorted(extra))}")
    return bad
