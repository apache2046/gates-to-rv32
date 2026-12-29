"""裁判：一份网表算得对不对，多大，多快，多耗电。没有算连线；布线以后的数看 pnr.py。

    check(m, func)            组合电路：两万组随机数加边角，和一个 Python 函数比。func 收到 {端口: 整数}，返回 {端口: 整数}
    prove(m, 源文件, top)     和 RTL 证明等价（触发器按名字配对，其余交给 ABC 的 cec）。返回（对不对，说明）
    timing(m)                 自己的时序程序（tools/netsta.py）：组合电路是最慢的一条路，有时钟的是最短周期，单位 ps
    opensta(m)                OpenSTA 再算一遍，顺便报功耗（µW）
    tool(名字, 源文件, top, …)  工具这一边：用 Yosys + ABC 综合同一份 RTL，可以换配方、目标延迟、加法器
    tools(…)                  把常用的几十种设置都试一遍，返回全部结果；front(…) 只留没有被别人同时比下去的
    size(m)                   贪心地换大小号：每次换掉最慢的路上最见效的一个。手工的和工具的都用它调，谁也不吃亏

功耗的口径：输入每 5 个周期翻一次（activity 0.2），100 MHz，活动率顺着门的功能往后推，没有算毛刺。只能拿来互相比，不是真实程序的功耗。
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import random
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cellnet as C  # noqa: E402
from cellnet import INFO, LIB, PDK, ROOT, library  # noqa: E402
import asic  # noqa: E402  (tools/)
import netcmp  # noqa: E402
import netsta  # noqa: E402
import pdks  # noqa: E402
from env import tool_env  # noqa: E402

STA = ROOT / ".tools" / "opensta" / "bin" / "sta"
VENV_STA = ROOT / ".tools" / "librelane" / "venv" / "bin" / "sta"
WORK = ROOT / "asic" / "hand" / "build"
_code: dict = {}


# ───────────────────────── 对不对 ─────────────────────────
def value(m: dict, ins: dict, mask: int) -> dict:
    """组合电路在很多组输入下的输出，一次算完：每根线是一个大整数，第 k 位是第 k 组的值。ins：{端口: [每一位的大整数]}"""
    val = {"0": 0, "1": mask, "x": 0, "z": 0}
    for name, bits in ins.items():
        for b, v in zip(m["ports"][name]["bits"], bits):
            val[b] = v
    todo = [(INFO[c["type"]], {k: b[0] for k, b in c["connections"].items() if b}) for c in m["cells"].values()]
    while todo:
        left = []
        for c, k in todo:
            pins = [q["name"] for q in c["pins"] if q["direction"] == "input"]
            if any(k.get(q) not in val for q in pins):
                left.append((c, k))
                continue
            for q in c["pins"]:
                if q["direction"] == "output" and q["name"] in k:
                    f = q["function"]
                    if f in ("0", "1"):
                        val[k[q["name"]]] = mask if f == "1" else 0
                        continue
                    if not f:
                        raise ValueError(f"{c['short']} 没有写明功能（触发器、三态门？），这里只算组合电路")
                    if f not in _code:
                        _code[f] = compile(re.sub(r"\b([A-Z]\w*)\b", r"v['\1']", f.replace("!", "~").replace("+", "|").replace("'", "")), f, "eval")
                    val[k[q["name"]]] = eval(_code[f], {"v": {x: val[k[x]] for x in pins}}) & mask
        if len(left) == len(todo):
            raise ValueError("有组合环，或者有的输入没有人驱动：" + "、".join(c["short"] for c, _ in left[:5]))
        todo = left
    return {name: [val[b] for b in q["bits"]] for name, q in m["ports"].items() if q["direction"] == "output"}


def check(m: dict, func, n: int = 20000, seed: int = 1, legal=None) -> str | None:
    """返回 None 表示全对，否则是一组反例。legal：哪些输入才算数（有“不在乎”的输入时用）。"""
    if bad := C.faults(m):                            # 两个门推同一根线：下面的仿真只看得见其中一个，会说全对
        return f"网表有错，{len(bad)} 处：" + "；".join(bad[:4])
    r, ports = random.Random(seed), {k: len(p["bits"]) for k, p in m["ports"].items() if p["direction"] == "input"}
    edge = lambda w: sorted({0, 1, (1 << w) - 1, (1 << w) - 2 & (1 << w) - 1, 1 << (w - 1), 0x55555555555555555555 & (1 << w) - 1, 0xAAAAAAAAAAAAAAAAAAAA & (1 << w) - 1})
    vec = []
    for _ in range(400):
        vec.append({k: r.choice(edge(w)) for k, w in ports.items()})
    for _ in range(n):
        vec.append({k: r.getrandbits(w) >> r.choice((0, 0, 0, r.randrange(w))) for k, w in ports.items()})
    if legal:
        vec = [v for v in vec if legal(v)]
    ins = {k: [sum(((v[k] >> i) & 1) << j for j, v in enumerate(vec)) for i in range(w)] for k, w in ports.items()}
    out = value(m, ins, (1 << len(vec)) - 1)
    for j, v in enumerate(vec):
        want = func(v)
        for k, bits in out.items():
            got = sum(((b >> j) & 1) << i for i, b in enumerate(bits))
            if got != want[k] & ((1 << len(bits)) - 1):
                return f"输入 {', '.join(f'{a}={x:#x}' for a, x in v.items())}：{k} 应当是 {want[k] & ((1 << len(bits)) - 1):#x}，网表算出 {got:#x}"
    return None


def prove(m: dict, sources, top: str, defs: str = "", work: Path | None = None, params: dict | None = None) -> tuple[bool, str]:
    """网表和 RTL 是不是同一个电路。sources：RTL 文件，路径从课程根目录写起。"""
    work = work or WORK / "prove" / f"{top}_{hashlib.sha256(json.dumps(m['cells'], sort_keys=True).encode()).hexdigest()[:10]}"
    work.parent.mkdir(parents=True, exist_ok=True)
    v = C.write({**m, "top": top}, work.with_suffix(".v"))
    src = " ".join(str(ROOT / s) for s in ([sources] if isinstance(sources, str) else sources))
    gold = netcmp.prepare(ROOT, src, work.with_suffix(".gold.json"), None, top, defs, params)
    gate = netcmp.prepare(ROOT, str(v), work.with_suffix(".gate.json"), str(LIB["tt"]), top, "", None, mapped=True)
    ok, msg = netcmp.compare(ROOT, work, gold, gate)
    return ok, "；".join(msg)


# ───────────────────────── 多快，多耗电 ─────────────────────────
def timing(m: dict, corner: str = "tt", clock: str = "clk") -> float:
    e = netsta.Sta(m, library(corner), PDK, clock).endpoints()
    return e[0]["need"] if e else 0.0


def path(m: dict, corner: str = "tt", clock: str = "clk") -> dict:
    s = netsta.Sta(m, library(corner), PDK, clock)
    return s.path(s.endpoints()[0])


TCL = """read_liberty {lib}
{more}read_verilog {net}
link_design {top}
{clock}
set_input_transition {slew} [all_inputs]
set_load {load} [all_outputs]
{spef}{extra}{power}
puts "SETUP [get_property [lindex [find_timing_paths -path_delay max] 0] slack]"
set h [lindex [find_timing_paths -path_delay min] 0]
if {{$h != ""}} {{ puts "HOLD [get_property $h slack]" }}
report_power
report_checks -path_delay max -fields {{cap slew fanout net}} -digits 4
exit
"""


def sta_run(folder: Path, net: str, top: str, spef: str | None = None, corner: str = "tt", clock: str | None = None, period: float = 10.0, activity: float = 0.2, extra: str = "", libs=(), tag: str = "sta",
            propagated: bool = False) -> dict:
    """OpenSTA 跑一次。period 的单位是 ns。返回 delay（组合电路：最慢的到达时间；有时钟：最短周期，都是 ps）、hold（ps）、power（µW）。"""
    ck = f"create_clock -name c -period {period} [get_ports {clock}]" + ("\nset_propagated_clock c" if propagated else "") if clock else f"create_clock -name c -period {period}"
    pins = f"[all_inputs -no_clocks]" if clock else "[all_inputs]"
    ck += f"\nset_input_delay 0 -clock c {pins}\nset_output_delay 0 -clock c [all_outputs]"
    pw = f"set_power_activity -input -activity {activity} -duty 0.5" if not clock else f"set_power_activity -global -activity {activity} -duty 0.5"
    text = TCL.format(lib=LIB[corner], more="".join(f"read_liberty {x}\n" for x in libs), net=net, top=top, clock=ck, slew=PDK["slew"], load=PDK["load_ff"] / 1000, spef=f"read_spef {spef}\n" if spef else "",
                      extra=extra + "\n" if extra else "", power=pw)
    (folder / f"{tag}.tcl").write_text(text, encoding="utf-8")
    exe = STA if STA.exists() else VENV_STA
    if not exe.exists():
        sys.exit("要有 OpenSTA：在课程根目录运行 python3 tools/setup.py --sta（或者装过版图工具 --gds 也行）")
    r = subprocess.run([str(exe), "-no_splash", "-exit", f"{tag}.tcl"], cwd=folder, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    log = r.stdout + r.stderr
    (folder / f"{tag}.log").write_text(log, encoding="utf-8")
    a, h, w = re.search(r"^SETUP ([-\d.e]+)", log, re.M), re.search(r"^HOLD ([-\d.e]+)", log, re.M), re.search(r"^Total\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", log, re.M)
    if not a or not w:
        raise RuntimeError(f"OpenSTA 没有给出结果（{folder / (tag + '.log')}）：" + log.strip()[-500:])
    return {"delay": 1000 * (period - float(a[1])), "hold": 1000 * float(h[1]) if h and clock else None, "power": 1e6 * float(w[4])}


def opensta(m: dict, corner: str = "tt", clock: str | None = None, **k) -> dict:
    d = WORK / "sta" / hashlib.sha256(json.dumps(m["cells"], sort_keys=True).encode()).hexdigest()[:12]
    d.mkdir(parents=True, exist_ok=True)
    C.write(m, d / "net.v")
    return sta_run(d, "net.v", m.get("top", "top"), corner=corner, clock=clock, **k)


# ───────────────────────── 工具这一边 ─────────────────────────
STANDARD = asic.abc_script


def keep_structure(recipe: str, target: int) -> str:
    """第三种配方：映射之前不重新组织逻辑，RTL 里写成什么结构就照着做。自己写好了前缀网络之类的结构时用。"""
    d = f"-D {target}"
    return "\n".join(["strash", "print_stats", f"map {d}", "topo", "stime", "buffer -c", "stime", f"upsize {d}", "stime", f"dnsize {d}", "stime -p"]) + "\n"


def tool(name: str, sources, top: str, recipe: str = "speed", target: int = 1000, adder: str | None = None, defs=(), params: dict | None = None, icg: bool = False, only: str = "") -> dict:
    """综合一次。recipe：area、speed（见 tools/asic.py）、keep（照 RTL 的结构）。返回网表。"""
    src = [sources] if isinstance(sources, str) else list(sources)
    kind = "speed" if recipe == "keep" else recipe
    d = asic.Design(f"hand_{name}" + ("_keep" if recipe == "keep" else ""), top, src, [*defs, *(f"{k}={v}" for k, v in (params or {}).items())], "")
    a = argparse.Namespace(pdk="sky130", corner="tt", recipe=kind, target=target, adder=adder, icg=icg, enflop=False, only=only, set=[], netlist=True)
    asic.abc_script = keep_structure if recipe == "keep" else STANDARD
    try:
        j = asic.Job(d, a)
        s = j.run()
    finally:
        asic.abc_script = STANDARD
    if s.get("missing"):
        raise FileNotFoundError(f"没有找到 {s['missing']}")
    return C.read(j.file(".v"), top)


def tools(name: str, sources, top: str, targets=(700, 1000, 1400, 2000, 3000, 5000), adders=(None, "sklansky", "ks", "han-carlson"), recipes=("area", "speed", "keep"), **k) -> list[dict]:
    """把工具的设置扫一遍，去掉一样的结果。目标延迟的单位是 ps，要跨过这个电路真正做得到的快慢，不然工具不会使劲。"""
    out, seen = [], set()
    for r in recipes:
        for ad in adders:
            for t in (targets if r != "area" else (1000,)):
                m = tool(name, sources, top, r, t, ad, **k)
                h = hashlib.sha256(json.dumps(C.count(m), sort_keys=True).encode()).hexdigest()
                row = {"how": f"{r} {ad or ''} {t}".replace("  ", " "), "net": m, "area": C.area(m), "delay": timing(m), "cells": len(m["cells"])}
                if (h, round(row["delay"])) not in seen:
                    seen.add((h, round(row["delay"])))
                    out.append(row)
    return out


def front(rows: list[dict], x: str = "area", y: str = "delay") -> list[dict]:
    """帕累托前沿：没有哪一个比它又小又快。"""
    good = [r for r in rows if not any(q[x] <= r[x] and q[y] <= r[y] and (q[x], q[y]) != (r[x], r[y]) for q in rows)]
    return sorted(good, key=lambda r: r[x])


# ───────────────────────── 换大小号 ─────────────────────────
SIZES: dict[str, list[str]] = {}
for _c in sorted(library()["cells"], key=lambda c: c["drive"] or 0):
    if _c["kind"] == "comb" and _c["drive"] and not _c["short"].startswith(("lpflow", "clk", "dly", "probe")):
        SIZES.setdefault(_c["base"], []).append(_c["name"])


def size(m: dict, seconds: float = 120, clock: str = "clk", limit_area: float = 1e9) -> dict:
    m = copy.deepcopy(m)
    best, t0, total = timing(m, clock=clock), time.time(), C.area(m)
    while time.time() - t0 < seconds:
        tries = []
        for st in path(m, clock=clock)["steps"]:
            c = m["cells"][st["inst"]]
            row = SIZES.get(INFO[c["type"]]["base"], [])
            if c["type"] not in row:
                continue
            i, old = row.index(c["type"]), c["type"]
            for j in (i - 1, i + 1, i + 2):
                if 0 <= j < len(row) and total + INFO[row[j]]["area"] - INFO[old]["area"] <= limit_area:
                    c["type"] = row[j]
                    tries.append((timing(m, clock=clock), INFO[row[j]]["area"] - INFO[old]["area"], st["inst"], row[j]))
                    c["type"] = old
        if not tries or min(tries)[0] >= best - 0.05:
            break
        best, more, inst, new = min(tries)
        total += more
        m["cells"][inst]["type"] = new
    return m


def table(rows: list[dict]) -> str:
    out = [f"{'':<34}{'单元':>6}{'面积 µm²':>9}{'延迟 ps':>8}{'功耗 µW':>8}"]
    for r in rows:
        out.append(f"{r['how']:<36}{r['cells']:>6}{r['area']:>11.0f}{r['delay']:>9.0f}" + (f"{r['power']:>10.1f}" if "power" in r else ""))
    return "\n".join(out)
