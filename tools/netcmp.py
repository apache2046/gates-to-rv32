#!/usr/bin/env python3
"""RTL 和综合出来的网表是不是同一个电路：不仿真，直接证明（逻辑等价性检查，LEC）。

    python3 tools/netcmp.py --top alu --lib 库.lib --gold "alu_pkg.sv alu.sv" --gate alu.v

做法：
  1. 两边各自展开成只有与门、反相器和触发器的样子（网表里的库单元按 .lib 里写的功能展开）；
  2. 按名字把两边的触发器一一配对，然后在触发器处剪断：触发器的输出当成电路的输入，触发器的输入当成电路的输出。
     这样每一拍该算的东西都露在外面，剩下的是纯组合逻辑；
  3. 交给 ABC 的 cec 证明每个输出在任何输入下都相等；不相等时给出一组反例。
只在一边有的触发器（综合时删掉的、或者多出来的）当成“取值任意”的输入：结论在它取任何值时都成立，才说明它可有可无。
用了时钟门控的网表（时钟脚上有逻辑）只能和同样写了时钟门控的 RTL 比。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from env import tool_env  # noqa: E402


class Netlist:
    """展开之后的一份网表：与门、反相器、存储单元，加上每根线的全部名字。"""

    def __init__(self, path: Path):
        mods = json.loads(path.read_text(encoding="utf-8"))["modules"]
        top = next(m for m in mods.values() if int(str(m["attributes"].get("top", "0")), 2))
        self.ports = {n: (p["direction"], p["bits"]) for n, p in top["ports"].items()}
        self.names: dict[int, list[str]] = {}
        for n, w in top["netnames"].items():
            if w.get("hide_name"):
                continue
            for i, b in enumerate(w["bits"]):
                if isinstance(b, int):
                    self.names.setdefault(b, []).append(f"{n}[{i + w.get('offset', 0)}]" if len(w["bits"]) > 1 else n)
        self.gates, self.regs = [], []
        for n, c in top["cells"].items():
            t, k = c["type"], {p: b[0] for p, b in c["connections"].items()}
            if t in ("$_AND_", "$_NOT_"):
                self.gates.append((t, k))
            elif t.startswith(("$_DFF", "$_ALDFF", "$_DLATCH")):
                m = re.match(r"^\$_(?:DFF|DLATCH)_([NP])([NP])([01])_$", t)
                if m:           # 带异步复位：统一成“高有效”，复位成 0 还是 1 写进引脚名，两边不同就比得出来
                    low, rst = m.group(2) == "N", k.pop("R")
                    if rst != ("1" if low else "0"):                 # 接在常数上、永远不会复位的，等于没有复位
                        k[f"R{m.group(3)}"] = ("not", rst) if low else rst
                self.regs.append((t, k))
            else:               # 展不开的黑盒（时钟门控单元）：和触发器一样在输出处剪断，比较它的每个输入
                outs = [p for p, d in c.get("port_directions", {}).items() if d == "output"]
                if t.startswith("$") or len(outs) != 1:
                    raise SystemExit(f"网表里还有没展开的单元 {t}（{n}），不能这样比较")
                self.regs.append((t, {"Q": k[outs[0]], **{p: b for p, b in k.items() if p != outs[0]}}))

    def reg_names(self, reg: tuple) -> set[str]:
        return set(self.names.get(reg[1]["Q"], []))


def prepare(cwd: Path, sources: str, out: Path, lib: str | None, top: str, defs: str = "", params: dict | None = None, mapped: bool = False) -> Netlist:
    """用 Yosys 展开。mapped：输入是综合后的网表，库单元按 .lib 里的 function、ff、latch 展开。"""
    par = "chparam " + " ".join(f"-set {k} {v}" for k, v in params.items()) + f" {top}; " if params else ""
    # 先把每个库单元都读成黑盒，再用写明了功能的那些盖掉：剩下的黑盒就是时钟门控这类没有 function 的单元
    cells = f"read_liberty -lib -ignore_miss_func {lib}; read_liberty -overwrite -ignore_miss_func {lib}; " if lib else ""
    ys = f"{cells}read_verilog -sv {defs} {sources}; {par}hierarchy -check -top {top}; proc; "
    if mapped:                  # 先看有没有两个单元推同一根线：展开以后就看不出来了，Yosys 会挑其中一个来算，照样能证明“相等”
        ys += "check; "
        # 原样展开，不做任何优化。实例名先藏起来：打平之后 “实例名.引脚名” 就不会混进信号的名字里
        ys += "rename -hide c:*; flatten -noscopeinfo; opt_expr; opt_clean; "
    else:                       # 存储器、运算符、状态机按综合时同样的步骤展开，只是不请 ABC 重新组织逻辑
        ys += f"flatten -noscopeinfo; synth -top {top} -flatten -noabc -run coarse:check; "
    ys += "dffunmap; simplemap; opt_expr; aigmap; opt_clean; delete t:$scopeinfo; "
    r = subprocess.run(["yosys", "-q", "-p", ys + f"write_json {out}"], cwd=cwd, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    if r.returncode:
        raise SystemExit("展开网表时出错：\n" + (r.stdout + r.stderr).strip()[-1500:])
    twice = re.findall(r"multiple conflicting drivers for (\S+?):?\n", r.stdout + r.stderr)
    if mapped and twice:
        raise SystemExit(f"网表里有 {len(twice)} 根线被两个单元同时推着，例如 {twice[0]}：这样的网表不能拿来证明")
    return Netlist(out)


def pair(a: Netlist, b: Netlist) -> tuple[list[tuple], list[tuple], list[tuple]]:
    """按名字配对。一根线可能有几个名字（一路传过层次），有一个相同就算同一个触发器。返回：成对的，只在 a 里的，只在 b 里的。"""
    short = lambda n, r: min(n.reg_names(r), key=lambda x: (len(x), x), default="?")
    index = {n: i for i, r in enumerate(b.regs) for n in b.reg_names(r)}
    pairs, used, only = [], set(), []
    for r in a.regs:
        hit = {index[n] for n in a.reg_names(r) if n in index} - used
        if len(hit) == 1:
            k = hit.pop()
            used.add(k)
            pairs.append((short(a, r), r, b.regs[k]))
        else:
            only.append((short(a, r), r))
    return pairs, only, [(short(b, r), r) for i, r in enumerate(b.regs) if i not in used]


def blif(n: Netlist, regs: list[tuple[str, tuple]], own: list[tuple[str, tuple]], other: list[str], out: Path) -> None:
    """剪开触发器，写成 ABC 读的 BLIF。reg.NAME 是输入（触发器现在的值），next.NAME.D 之类是输出。
    own：只在这一边有的触发器，输出当成任意的输入 free.NAME；other：只在另一边有的，这边也补一个同名的输入，用不到。"""
    ins, outs, body = [], [], []
    wire = lambda b: {"0": "zero", "1": "one", "x": "zero", "z": "zero"}.get(b, f"n{b}")
    alias = lambda src, dst, inv=False: body.append(f".names {src} {dst}\n{'0' if inv else '1'} 1")
    for name, (way, bits) in sorted(n.ports.items()):
        for i, b in enumerate(bits):
            full = f"{name}[{i}]" if len(bits) > 1 else name
            if way == "input":
                ins.append(f"in.{full}")
                alias(ins[-1], wire(b))
            else:
                outs.append(f"out.{full}")
                alias(wire(b), outs[-1])
    for name, (_, k) in regs:
        ins.append(f"reg.{name}")
        alias(ins[-1], wire(k["Q"]))
        for pin, b in sorted(k.items()):
            if pin != "Q":
                outs.append(f"next.{name}.{pin}")
                alias(wire(b[1] if isinstance(b, tuple) else b), outs[-1], isinstance(b, tuple))
    for name, k in sorted([(m, r[1]) for m, r in own] + [(m, None) for m in other], key=lambda x: x[0]):
        ins.append(f"free.{name}")
        if k:
            alias(ins[-1], wire(k["Q"]))
    for t, k in n.gates:
        body.append(f".names {wire(k['A'])} {wire(k['B'])} {wire(k['Y'])}\n11 1" if t == "$_AND_" else f".names {wire(k['A'])} {wire(k['Y'])}\n0 1")
    out.write_text(".model top\n.inputs " + " ".join(ins) + "\n.outputs " + " ".join(outs) + "\n.names one\n1\n.names zero\n" + "\n".join(body) + "\n.end\n", encoding="utf-8")


def buses(n: Netlist, pattern: str) -> str:
    """反例里一位一位的取值并成 a = 32'h…；全是 0 的宽信号不写。"""
    got = dict(re.findall(r"in\.(\S+)=([01])", pattern))
    out = []
    for name, (way, bits) in sorted(n.ports.items()):
        if way != "input":
            continue
        w = len(bits)
        v = sum(int(got.get(f"{name}[{i}]" if w > 1 else name, "0")) << i for i in range(w))
        if v or w <= 8:
            out.append(f"{name} = {w}'h{v:x}" if w > 1 else f"{name} = {v}")
    return "，".join(out) + ("，并且触发器里是特定的一组值" if re.search(r"(?:reg|free)\.\S+=1", pattern) else "")


def place(name: str) -> str:
    kind, _, rest = name.partition(".")
    if kind == "out":
        return f"输出 {rest}"
    reg, _, pin = rest.rpartition(".")
    return f"触发器 {reg} 的下一个值" if pin == "D" else f"触发器 {reg} 的 {pin} 脚"


def compare(cwd: Path, work: Path, gold: Netlist, gate: Netlist, timeout: int = 1800) -> tuple[bool, list[str]]:
    """返回（是否等价，要打印的几行）。"""
    pairs, more, extra = pair(gold, gate)
    msg = [f"触发器和锁存器：RTL 里 {len(gold.regs):,} 个，网表里 {len(gate.regs):,} 个，按名字配上 {len(pairs):,} 对"] if gold.regs or gate.regs else []
    if {n: (d, len(b)) for n, (d, b) in gold.ports.items()} != {n: (d, len(b)) for n, (d, b) in gate.ports.items()}:
        return False, msg + ["两边的端口不一样"]
    kinds = {p for _, r, s in pairs for p in (set(r[1]) ^ set(s[1]))}
    if kinds:
        return False, msg + [f"配对的触发器引脚不一样（{'、'.join(sorted(kinds))}）：一边有异步复位或使能，另一边没有"]
    a, b = work.with_name(work.name + ".gold.blif"), work.with_name(work.name + ".gate.blif")
    blif(gold, [(n, r) for n, r, _ in pairs], more, [n for n, _ in extra], a)
    blif(gate, [(n, s) for n, _, s in pairs], extra, [n for n, _ in more], b)
    r = subprocess.run(["yosys-abc", "-c", f"cec -T {timeout} {a.resolve()} {b.resolve()}"], cwd=cwd, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    text = r.stdout + r.stderr
    n_out = len(re.search(r"^\.outputs (.*)$", a.read_text(encoding="utf-8"), re.M).group(1).split())
    ok = "Networks are equivalent" in text
    for who, one in (("RTL", more), ("网表", extra)):
        if one:
            msg.append(f"只在{who}里有的触发器 {len(one)} 个，例如 {one[0][0]}" + ("；它们取任何值，下面的结论都成立" if ok else ""))
    if ok:
        return True, msg + [f"要比较的输出 {n_out:,} 个（输出端口，加上每个触发器的下一个值），在任何输入下全都相等"]
    m = re.search(r"Verification failed for at least (\d+) outputs", text)
    diff = re.findall(r"Output (\S+): Value in Network1 = ([01])\. Value in Network2 = ([01])\.", text)
    if diff or m:
        msg.append(f"至少有 {m.group(1) if m else len(diff)} 个地方不相等" + (f"，例如{place(diff[0][0])}：RTL 算出 {diff[0][1]}，网表算出 {diff[0][2]}" if diff else ""))
        pat = re.search(r"Input pattern:(.*?)(?:\n\s*\n|$)", text, re.S)
        if pat:
            msg.append("能看出差别的一组输入：" + buses(gold, pat.group(1)))
        return False, msg
    return False, msg + ["没有得出结论：" + text.strip()[-300:]]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--top", required=True)
    ap.add_argument("--lib", help="网表用的 .lib（两边都是 RTL 时不写）")
    ap.add_argument("--gold", required=True, help="作为标准的源文件，用空格隔开")
    ap.add_argument("--gate", required=True, help="要检查的网表或另一份 RTL")
    ap.add_argument("--defs", default="", help="两边共用的宏，如 -DTRAPS")
    ap.add_argument("--work", type=Path, default=Path("build/netcmp"), help="中间文件的路径前缀")
    a = ap.parse_args()
    a.work.parent.mkdir(parents=True, exist_ok=True)
    cwd = Path.cwd()
    gold = prepare(cwd, a.gold, a.work.with_name(a.work.name + ".gold.json").resolve(), None, a.top, a.defs)
    gate = prepare(cwd, a.gate, a.work.with_name(a.work.name + ".gate.json").resolve(), a.lib, a.top, a.defs, mapped=bool(a.lib))
    ok, msg = compare(cwd, a.work, gold, gate)
    print("\n".join(msg))
    print(f"PASS  {a.top}：两边等价" if ok else f"FAIL  {a.top}：两边不等价")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
