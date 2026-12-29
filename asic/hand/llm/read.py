#!/usr/bin/env python3
"""把一份小网表按先后次序打印出来，一行一个单元，写成式子。看懂搜索找到的窍门，才能把它讲给别人、写回 RTL。

    python3 read.py rr8 0             nets/rr8_0.v；第二个数是哪一档时间，ps，0 表示不限
    python3 read.py 文件.v 顶层名
    python3 read.py rr8 0 sv          写成 RTL：一个单元一条 assign，结构一点不变，单元的名字不要了。拿去给工具，看它自己挑单元能做到多小
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import pdks  # noqa: E402


def lines(m: dict) -> list[tuple[str, str, str]]:
    """→ [（单元，输出，式子）]，后面的只用前面已经有的线。"""
    name = {b: f"{k}{i}" if len(p["bits"]) > 1 else k for k, p in m["ports"].items() if p["direction"] == "input" for i, b in enumerate(p["bits"])}
    outs = {}                                               # 两个输出共用一根线时，用前面那个的名字
    for k, p in m["ports"].items():
        if p["direction"] == "output":
            for i, b in enumerate(p["bits"]):
                outs.setdefault(b, f"{k}{i}" if len(p["bits"]) > 1 else k)
    todo, out, n = dict(m["cells"]), [], 0
    while todo:
        ready = [i for i, c in todo.items() if all(c["connections"][q][0] in name or c["connections"][q][0] in ("0", "1") for q in C.INS[pdks.short_of(C.PDK, c["type"])])]
        if not ready:
            raise ValueError("有组合环")
        for i in ready:
            c = todo.pop(i)
            s, k = pdks.short_of(C.PDK, c["type"]), {q: b[0] for q, b in c["connections"].items()}
            for q in C.OUTS[s]:
                if q in k:
                    if k[q] not in outs:
                        n += 1
                    name[k[q]] = outs.get(k[q], f"w{n}")
                    out.append((s, name[k[q]], formula(s, q, {p: name.get(k[p], k[p]) for p in C.INS[s]})))
    return out


SHAPE = {"nand2": "!(A B)", "nand3": "!(A B C)", "nand4": "!(A B C D)", "nor2": "!(A | B)", "nor3": "!(A | B | C)", "nor4": "!(A | B | C | D)", "and2": "A B", "and3": "A B C", "and4": "A B C D", "or2": "A | B", "or3": "A | B | C", "or4": "A | B | C | D",
         "nand2b": "!(!A_N B)", "nor2b": "!(A | !B_N)", "and2b": "!A_N B", "or2b": "A | !B_N", "nand3b": "!(!A_N B C)", "nor3b": "!(A | B | !C_N)", "and3b": "!A_N B C", "or3b": "A | B | !C_N", "inv": "!A", "buf": "A", "clkbuf": "A", "clkinv": "!A",
         "a21oi": "!(A1 A2 | B1)", "o21ai": "!((A1 | A2) B1)", "a21o": "A1 A2 | B1", "o21a": "(A1 | A2) B1", "a22oi": "!(A1 A2 | B1 B2)", "o22ai": "!((A1 | A2) (B1 | B2))", "a22o": "A1 A2 | B1 B2", "o22a": "(A1 | A2) (B1 | B2)",
         "a211oi": "!(A1 A2 | B1 | C1)", "o211ai": "!((A1 | A2) B1 C1)", "a211o": "A1 A2 | B1 | C1", "o211a": "(A1 | A2) B1 C1", "a31oi": "!(A1 A2 A3 | B1)", "o31ai": "!((A1 | A2 | A3) B1)", "a31o": "A1 A2 A3 | B1", "o31a": "(A1 | A2 | A3) B1",
         "a32oi": "!(A1 A2 A3 | B1 B2)", "o32ai": "!((A1 | A2 | A3) (B1 | B2))", "a221oi": "!(A1 A2 | B1 B2 | C1)", "o221ai": "!((A1 | A2) (B1 | B2) C1)", "a222oi": "!(A1 A2 | B1 B2 | C1 C2)", "a41oi": "!(A1 A2 A3 A4 | B1)", "o41ai": "!((A1 | A2 | A3 | A4) B1)",
         "a21boi": "!(A1 A2 | !B1_N)", "o21bai": "!((A1 | A2) !B1_N)", "a21bo": "A1 A2 | !B1_N", "o21ba": "(A1 | A2) !B1_N", "a2bb2oi": "!(!A1_N !A2_N | B1 B2)", "o2bb2ai": "!((!A1_N | !A2_N) (B1 | B2))", "xor2": "A ^ B", "xnor2": "!(A ^ B)", "mux2": "S A1 | !S A0",
         "mux2i": "!(S A1 | !S A0)", "maj3": "A B | A C | B C", "nor4b": "!(A | B | C | !D_N)", "nand4b": "!(!A_N B C D)", "a311oi": "!(A1 A2 A3 | B1 | C1)", "o311ai": "!((A1 | A2 | A3) B1 C1)", "a2111oi": "!(A1 A2 | B1 | C1 | D1)", "o2111ai": "!((A1 | A2) B1 C1 D1)", "o221a": "(A1 | A2) (B1 | B2) C1", "a221o": "A1 A2 | B1 B2 | C1", "a32o": "A1 A2 A3 | B1 B2", "o32a": "(A1 | A2 | A3) (B1 | B2)", "a311o": "A1 A2 A3 | B1 | C1", "o311a": "(A1 | A2 | A3) B1 C1", "and4b": "!A_N B C D", "or4b": "A | B | C | !D_N", "xor3": "A ^ B ^ C", "xnor3": "!(A ^ B ^ C)"}


def formula(short: str, pin: str, on: dict) -> str:
    base = short.rsplit("_", 1)[0]
    f = SHAPE.get(base) or next(p["function"] for p in C.SHORT[short]["pins"] if p["name"] == pin)
    return re.sub(r"\b[A-Z]\w*\b", lambda x: on.get(x[0], x[0]), f)


def rtl(m: dict, top: str) -> str:
    """一个单元一条 assign。"""
    pins = {f"{k}{i}" if len(p["bits"]) > 1 else k: f"{k}[{i}]" if len(p["bits"]) > 1 else k for k, p in m["ports"].items() for i in range(len(p["bits"]))}
    rows = lines(m)
    out = [f"// 由 nets/ 里的网表写成的式子：python3 read.py {top} … sv", f"module {top} ("]
    out += [f"    {p['direction']:<6} logic {'[' + str(len(p['bits']) - 1) + ':0]' if len(p['bits']) > 1 else '':<7} {k}" for k, p in m["ports"].items()]
    out[2:] = [x + "," for x in out[2:-1]] + [out[-1]]
    own = [y for _, y, _ in rows if y not in pins]
    out += [");"] + [f"    logic {', '.join(own[i:i + 12])};" for i in range(0, len(own), 12)]
    for _, y, e in rows:
        e = re.sub(r"(?<=[\w)]) +(?=[(!\w])", " & ", e).replace("!", "~")
        out.append(f"    assign {pins.get(y, y)} = {re.sub(r'[A-Za-z_]' + chr(92) + 'w*', lambda x: pins.get(x[0], x[0]), e)};")
    source = {b: f"{k}[{i}]" if len(p["bits"]) > 1 else k for k, p in m["ports"].items() if p["direction"] == "input" for i, b in enumerate(p["bits"])} | {"0": "1'b0", "1": "1'b1"}
    for k, p in m["ports"].items():
        if p["direction"] == "output":
            for i, b in enumerate(p["bits"]):
                me, first = pins[f"{k}{i}" if len(p["bits"]) > 1 else k], source.setdefault(b, pins[f"{k}{i}" if len(p["bits"]) > 1 else k])
                if first != me:                                 # 直接连着输入、常数，或者和前面一个输出共用一根线
                    out.append(f"    assign {me} = {first};")
    return "\n".join(out) + "\nendmodule\n"


def check_shapes() -> str | None:
    """上面那张表是手写的，和工艺库里的功能逐个比一遍。"""
    import itertools
    for base, f in SHAPE.items():
        s = next(x for x in C.SHORT if x.rsplit("_", 1)[0] == base)
        pins = C.INS[s]
        lib = next(p["function"] for p in C.SHORT[s]["pins"] if p["direction"] == "output")

        def val(t: str, v: dict, mine: bool) -> int:
            if mine:
                t = re.sub(r"(\w+|\))(?= +[(!A-Z])", r"\1 &", t)
            t = t.replace("!", "~").replace("+", "|").replace("'", "")
            return eval(re.sub(r"\b([A-Z]\w*)\b", r"v['\1']", t), {"v": v}) & 1                      # noqa: S307
        for bits in itertools.product((0, 1), repeat=len(pins)):
            v = dict(zip(pins, bits))
            if val(f, v, True) != val(lib, v, False):
                return f"{base}：{f} 和库里的 {lib} 不一样，{v}"
    return None


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["shapes"]:
        e = check_shapes()
        print(e or f"PASS  {len(SHAPE)} 种单元的式子和库里的功能一样")
        sys.exit(bool(e))
    if a[2:] == ["sv"]:
        print(rtl(C.read(HERE / "nets" / f"{a[0]}_{a[1]}.v", a[0]), a[0]), end="")
        sys.exit(0)
    if len(a) != 2:
        sys.exit(__doc__)
    f, top = (Path(a[0]), a[1]) if a[0].endswith(".v") else (HERE / "nets" / f"{a[0]}_{a[1]}.v", a[0])
    net = C.read(f, top)
    print(f"{C.area(net):.1f} µm²，{J.timing(net):.0f} ps，{len(net['cells'])} 个单元")
    for s, y, e in lines(net):
        print(f"  {y:<6} = {e:<44}{s}")
