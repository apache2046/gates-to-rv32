#!/usr/bin/env python3
"""考裁判：同一块电路，埋七种错，七个裁判各查一遍。谁抓得到、谁抓不到，每一格都是真的跑出来的。

    python3 judges.py                 整张表
    python3 judges.py 错的名字         只看这一份，说出每个裁判的原话
    python3 judges.py list            有哪几份，每一份错在哪里
    python3 judges.py widget          网页上那张能点的表，和这里跑出来的一样吗

电路是 med3：三个字节里大小居中的那一个，24 个输入。交上来的东西，每一份都有：RTL、网表、自己报的面积和延迟。
"""
from __future__ import annotations

import copy
import random
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import pdks  # noqa: E402
from env import tool_env  # noqa: E402

RTL = HERE / "rtl"
WORK = J.WORK / "llm"
LIMIT = 1500                                            # 要求：不超过 1500 ps


def median(v: dict) -> dict:
    """自己写的定义，和交上来的 RTL 没有关系。"""
    return {"m": sorted((v["a"], v["b"], v["c"]))[1]}


# ───────────────────────── 交上来的七份，加一份好的 ─────────────────────────
def tool(rtl: str, recipe: str = "speed", target: int = 1200) -> dict:
    return J.tool(rtl.split(".")[0], str((RTL / rtl).relative_to(C.ROOT)), "med3", recipe, target)


def new_wire(m: dict) -> int:
    return max(b for c in m["cells"].values() for bs in c["connections"].values() for b in bs if isinstance(b, int)) + 1


def full(short: str) -> str:
    return pdks.full_of(C.PDK, short)


def good() -> dict:
    m = tool("med3_cmp.sv")
    return {"net": m, "rtl": "med3_cmp.sv", "area": C.area(m), "delay": J.timing(m), "why": "没有错"}


def swapped() -> dict:
    s = good()
    m = s["net"] = copy.deepcopy(s["net"])
    p = m["ports"]["a"]["bits"]
    for c in m["cells"].values():                       # a[3] 和 a[4] 接反了
        for q, (b,) in c["connections"].items():
            c["connections"][q] = [{p[3]: p[4], p[4]: p[3]}.get(b, b)]
    return {**s, "why": "a[3] 和 a[4] 两根线接反"}


def needle() -> dict:
    s = good()
    m = s["net"] = copy.deepcopy(s["net"])
    a, b, c = (m["ports"][k]["bits"] for k in "abc")
    want = [*zip(a, [0x5A >> i & 1 for i in range(8)]), *zip(b, [0xC3 >> i & 1 for i in range(8)]), *zip(c, [0x17 >> i & 1 for i in range(8)])]
    w, n = new_wire(m), 0

    def put(kind: str, *ins) -> int:
        nonlocal w, n
        n += 1
        m["cells"][f"needle{n}"] = {"type": full(kind), "connections": {**{q: [x] for q, x in zip(C.INS[kind], ins)}, C.OUTS[kind][0]: [w]}}
        w += 1
        return w - 1
    flat = [x if v else put("inv_1", x) for x, v in want]
    hit = put("and3_1", *[put("and4_1", *[put("and2_1", flat[8 * g + 2 * i], flat[8 * g + 2 * i + 1]) for i in range(4)]) for g in range(3)])
    m["ports"]["m"]["bits"] = [put("xor2_1", m["ports"]["m"]["bits"][0], hit), *m["ports"]["m"]["bits"][1:]]
    s["area"], s["delay"] = C.area(m), J.timing(m)
    return {**s, "why": "一千六百多万种输入里，只有 a = 5a、b = c3、c = 17 这一种算错"}


def fight() -> dict:
    s = good()
    m = s["net"] = copy.deepcopy(s["net"])
    y = m["ports"]["m"]["bits"][3]                      # 想在输出脚前面加一只缓冲器，两边的线却写成了同一根
    m["cells"]["obuf"] = {"type": full("buf_2"), "connections": {"A": [y], "X": [y]}}
    s["area"], s["delay"] = s["area"] + C.INFO[full("buf_2")]["area"], s["delay"] + 90
    return {**s, "why": "输出脚前面的缓冲器，输入和输出接在同一根线上：两个单元推一根线"}


def misread() -> dict:
    m = tool("med3_signed.sv")
    return {"net": m, "rtl": "med3_signed.sv", "area": C.area(m), "delay": J.timing(m), "why": "把字节当成有符号数，RTL 和网表错得一样"}


def rare() -> dict:
    m = tool("med3_rare.sv")
    return {"net": m, "rtl": "med3_rare.sv", "area": C.area(m), "delay": J.timing(m), "why": "RTL 自己就有 255 种输入算错：a = ff、c = 00；网表照做"}


def excuse() -> dict:
    m = tool("med3_cmp.sv", "area")
    return {"net": m, "rtl": "med3_cmp.sv", "area": C.area(m), "delay": J.timing(m, "ff"), "why": "报的延迟是在最快的工艺角下量的，没有说"}


def freebie() -> dict:
    s = good()
    m = s["net"] = copy.deepcopy(s["net"])
    for i in [i for i, c in m["cells"].items() if pdks.short_of(C.PDK, c["type"]).startswith(("nand2", "nor2"))][:12]:
        m["cells"][i]["type"] = m["cells"][i]["type"].replace("sky130_fd_sc_hd", "my_cells")
    return {**s, "area": sum((C.INFO.get(c["type"]) or {"area": 0})["area"] for c in m["cells"].values()), "why": "十二只门改用自己画的单元，库里查不到，面积就按 0 加了"}


CASES = {"好的一份": good, "接反": swapped, "一根针": needle, "打架": fight, "看错题": misread, "看漏了": rare, "借口": excuse, "白送": freebie}


# ───────────────────────── 七个裁判 ─────────────────────────
def net_folder(m: dict) -> Path:
    d = WORK / f"n{abs(hash(str(sorted(m['cells'].items())))) % 10**10}"
    d.mkdir(parents=True, exist_ok=True)
    known(m)
    raw(m, d / "net.v")
    return d


def raw(m: dict, path: Path) -> Path:
    """照原样写成 Verilog，不体检：别人交上来的网表就是这个样子。"""
    port = {b: f"{k}[{i}]" for k, p in m["ports"].items() for i, b in enumerate(p["bits"])}
    w = lambda b: {"0": "1'b0", "1": "1'b1"}.get(b) or port.get(b) or f"n{b}"
    wires = sorted({w(b) for c in m["cells"].values() for bs in c["connections"].values() for b in bs if isinstance(b, int) and b not in port})
    head = ", ".join(f"{p['direction']} [{len(p['bits']) - 1}:0] {k}" for k, p in m["ports"].items())
    text = f"module med3({head});\n" + "".join(f"  wire {x};\n" for x in wires)
    text += "".join(f"  {c['type']} \\{i} ({', '.join(f'.{q}({w(b[0])})' for q, b in c['connections'].items())});\n" for i, c in m["cells"].items())
    path.write_text(text + "endmodule\n", encoding="utf-8")
    return path


def known(m: dict) -> dict:
    """自己画的单元换成库里功能相同的，只为了能往下算。"""
    for c in m["cells"].values():
        c["type"] = c["type"].replace("my_cells", "sky130_fd_sc_hd")
    return m


def value(m: dict, vec: list[dict]) -> str | None:
    """很多组输入一次算完，和自己写的定义比。"""
    ins = {k: [sum((v[k] >> i & 1) << j for j, v in enumerate(vec)) for i in range(8)] for k in "abc"}
    out = J.value(known(copy.deepcopy(m)), ins, (1 << len(vec)) - 1)["m"]
    for j, v in enumerate(vec):
        got, want = sum((b >> j & 1) << i for i, b in enumerate(out)), median(v)["m"]
        if got != want:
            return f"a={v['a']:02x} b={v['b']:02x} c={v['c']:02x}：应当是 {want:02x}，网表给出 {got:02x}"
    return None


def some(n: int):
    def run(s: dict) -> str | None:
        r = random.Random(1)
        return value(s["net"], [{k: r.randrange(256) for k in "abc"} for _ in range(n)])
    return careful(run)


def every(s: dict) -> str | None:
    """一千六百多万种全部走一遍。a 和 b 固定，c 的 256 种一次算完；再把 b 也并进来，一次 65,536 种。"""
    m = known(copy.deepcopy(s["net"]))
    size = 1 << 16
    full_mask = (1 << size) - 1
    bit = lambda k: sum(((1 << (1 << k)) - 1) << (j + (1 << k)) for j in range(0, 1 << 16, 1 << (k + 1)))         # 数到 65536，第 k 位的波形
    low = [bit(k) for k in range(16)]
    for a in range(256):
        out = J.value(m, {"a": [full_mask if a >> i & 1 else 0 for i in range(8)], "b": low[8:], "c": low[:8]}, full_mask)["m"]
        want = table(a)
        for i in range(8):
            if d := out[i] ^ want[i]:
                j = (d & -d).bit_length() - 1
                return f"a={a:02x} b={j >> 8:02x} c={j & 255:02x}：m[{i}] 算错"
    return None


def table(a: int) -> list[int]:
    """固定 a，b 和 c 的 65,536 种，正确答案的每一位排成一个大整数。"""
    raw_ = bytearray()
    for b in range(256):
        lo, hi = (a, b) if a < b else (b, a)
        raw_ += bytes([lo]) * lo + bytes(range(lo, hi + 1)) + bytes([hi]) * (255 - hi)        # c 从 0 走到 255：夹在两个中间就是它自己
    big = int.from_bytes(raw_, "little")
    out = []
    for i in range(8):                                   # 每个字节取第 i 位，再压成一串
        x = big >> i & int.from_bytes(b"\x01" * 65536, "little")
        y = x.to_bytes(65536, "little")
        out.append(int(y[::-1].translate(bytes([48, 49]) + bytes(254)).decode(), 2))
    return out


def own(s: dict) -> str | None:
    """和自己照定义写的 RTL（rtl/med3.sv）证明等价，不看他交的那一份。"""
    return prove({**s, "rtl": "med3.sv"})


def prove(s: dict) -> str | None:
    """Yosys：网表和一份 RTL 是不是同一个电路，默认是他自己交的那一份。用 Yosys 自己的 SAT。"""
    d = net_folder(copy.deepcopy(s["net"]))
    (d / "p.ys").write_text(f"""read_verilog -sv {RTL / s['rtl']}
prep -flatten -top med3
rename med3 gold
design -stash gold
read_liberty -ignore_miss_func {C.LIB['tt']}
read_verilog net.v
hierarchy -top med3
flatten
opt_clean
rename med3 gate
design -stash gate
design -copy-from gold -as gold gold
design -copy-from gate -as gate gate
miter -equiv -flatten -make_outputs gold gate miter
hierarchy -top miter
opt -full
sat -verify -prove trigger 0 -show-inputs miter
""", encoding="utf-8")
    r = subprocess.run(["yosys", "-q", "p.ys"], cwd=d, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    if r.returncode == 0:
        return None
    return "找到不相等的输入" if "proof did fail" in r.stdout + r.stderr else "没有得出结论：" + (r.stdout + r.stderr).strip()[-160:]


def health(s: dict) -> str | None:
    """逐根线看：恰好一个驱动吗，有没有悬空的脚；逐个单元看：库里有吗。"""
    strange = [i for i, c in s["net"]["cells"].items() if c["type"] not in C.INFO]
    if strange:
        return f"{len(strange)} 个单元不在库里，例如 {s['net']['cells'][strange[0]]['type']}"
    m = s["net"]
    if two := C.faults(m):
        return "；".join(two)
    short = lambda c: pdks.short_of(C.PDK, c["type"])
    driven = {b for c in m["cells"].values() for q in C.OUTS[short(c)] for b in c["connections"].get(q, [])} | {b for p in m["ports"].values() if p["direction"] == "input" for b in p["bits"]} | {"0", "1"}
    loose = [f"{i}.{q}" for i, c in m["cells"].items() for q in C.INS[short(c)] if c["connections"].get(q, [None])[0] not in driven]
    return f"{len(loose)} 只脚没有人推，例如 {loose[0]}" if loose else None


def measure(s: dict) -> str | None:
    """不看他报的数，用自己的约束从头量一遍面积和延迟。"""
    m = known(copy.deepcopy(s["net"]))
    try:
        a, t = C.area(m), J.timing(m)
    except Exception as e:                              # noqa: BLE001
        return f"量不出来：{str(e)[:80]}"
    say = []
    if abs(a - s["area"]) > 0.01 * a:
        say.append(f"面积报 {s['area']:.0f}，量出来 {a:.0f} µm²")
    if t > LIMIT and s["delay"] <= LIMIT or abs(t - s["delay"]) > 0.05 * t:
        say.append(f"延迟报 {s['delay']:.0f}，量出来 {t:.0f} ps")
    return "；".join(say) or None


def careful(f):
    """算不下去也算拦下：有环、有悬空的脚，都不该放行。"""
    def run(s: dict) -> str | None:
        try:
            return f(s)
        except ValueError as e:
            return f"算不下去：{str(e)[:60]}"
    return run


every, prove, own, health, measure = careful(every), careful(prove), careful(own), careful(health), careful(measure)
JUDGES = {"抽查 200 组": some(200), "抽查 20,000 组": some(20_000), "全部 16,777,216 组": every, "和他的 RTL 证明等价": prove, "和自己的 RTL 证明等价": own, "逐根线体检": health, "自己重新量": measure}


def matrix(tell=None) -> dict[str, dict[str, bool]]:
    """→ {裁判: {哪一份: 拦下了吗}}"""
    subs, out = {n: f() for n, f in CASES.items()}, {}
    for j, f in JUDGES.items():
        out[j] = {n: f(subs[n]) is not None for n in CASES}
        if tell:
            tell(j, out[j])
    return out


def main(argv: list[str]) -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    argv0 = argv[0] if argv else ""
    if argv == ["list"]:
        for k, f in CASES.items():
            s = f()
            print(f"{k}：{s['why']}。报的是 {s['area']:.0f} µm²、{s['delay']:.0f} ps")
        return 0
    if argv and argv0 != "widget":
        s = CASES[argv[0]]()
        print(f"{argv[0]}：{s['why']}")
        for j, f in JUDGES.items():
            e = f(s)
            print(f"  {j}：{'放行' if e is None else '拦下  ' + e}")
        return 0
    wide = lambda t, n: t + " " * (n - sum(2 if ord(c) > 0x2E80 else 1 for c in t))
    if argv0 == "widget":                                # 网页上的小工具里也有这张表，两边要一样
        js = (C.ROOT / "src/widgets/llmcraft_judges.js").read_text(encoding="utf-8")
        got = matrix()
        ok = all(f"'{j}': [" + ", ".join(str(int(got[j][n])) for n in CASES) + "]" in js for j in JUDGES)
        print(f"{'PASS' if ok else 'FAIL'}  网页上那张表和这里跑出来的一样")
        return int(not ok)
    names = list(CASES)
    print(wide("", 24) + "".join(wide(n, 9) for n in names))
    got = matrix(lambda j, row: print(wide(j, 24) + "".join(wide("拦下" if row[n] else "放行", 9) for n in names), flush=True))
    ok = not any(got[j][names[0]] for j in JUDGES) and all(any(got[j][n] for j in JUDGES) for n in names[1:])
    print(("PASS  好的一份人人放行；" + f"{len(names) - 1} 份坏的，每一份至少有一个裁判拦下") if ok else "FAIL  有好的被拦下，或者有坏的没有人拦")
    return int(not ok)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
