#!/usr/bin/env python3
"""读陌生的 RTL 时的帮手：先自己在源代码里找，再用它核对。它不看注释、不猜名字，只看综合工具眼里的电路。

    python3 look.py facts 核 核 …           先掂掂分量：几个文件，几行代码，几行注释，几条断言，几个参数
    python3 look.py tree 核                 模块树：每个模块自己有几位触发器、几位存储器数组
    python3 look.py regs 核 [模块] [--n 20]  最宽的那些寄存器叫什么、写在哪个文件的哪一行
    python3 look.py next 核 信号             这个信号下一个周期的值从哪里来，各在什么条件下
                                            从上往下看，第一行满足的算数；信号可以带上模块或实例的名字，例如 frontend.fetch_addr
    python3 look.py uses 核 信号             谁在用这个信号

核的名字见 python3 flow.py list。先跑 python3 tools/setup_cores.py 把别人的核下载下来。
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import flow  # noqa: E402
from compare import reader, short, yosys  # noqa: E402
from cores import CORES, SOURCES  # noqa: E402

FF = {"$dff", "$adff", "$dffe", "$adffe", "$sdff", "$sdffe", "$sdffce", "$aldff", "$aldffe", "$dffsr", "$dffsre", "$ff"}
BINARY = {"$add": "+", "$sub": "-", "$mul": "*", "$and": "&", "$or": "|", "$xor": "^", "$xnor": "~^", "$eq": "==", "$ne": "!=", "$eqx": "===", "$nex": "!==",
          "$lt": "<", "$le": "<=", "$gt": ">", "$ge": ">=", "$logic_and": "&&", "$logic_or": "||", "$shl": "<<", "$shr": ">>", "$sshl": "<<<",
          "$sshr": ">>>", "$shift": ">>", "$shiftx": ">>"}
UNARY = {"$not": "~", "$logic_not": "!", "$reduce_or": "|", "$reduce_and": "&", "$reduce_xor": "^", "$reduce_bool": "", "$neg": "-", "$pos": ""}


def netlist(name: str) -> dict:
    """Yosys 读入、把 always 块翻译成触发器和多路选择器之后的样子。不优化，所以还看得出原来的写法。"""
    c = flow.core(name)
    out = flow.BUILD / "look" / f"{name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    script = reader(name, True, "dut").rsplit("; read_verilog", 1)[0] + "; hierarchy -top dut; proc -norom; opt_clean"
    h = hashlib.sha256(script.encode())
    for f in flow.sources(c):
        h.update(f.read_bytes())
    stamp = out.with_suffix(".stamp")
    if not out.exists() or not stamp.exists() or stamp.read_text() != h.hexdigest():
        p = yosys(None, f"{script}; write_json {short(out)}")
        if p.returncode:
            sys.exit(p.stdout[-2000:])
        stamp.write_text(h.hexdigest())
    return json.loads(out.read_text(encoding="utf-8"))["modules"]


def plain(module: str) -> str:
    """$paramod$1a2b…\\serv_ctrl → serv_ctrl；ibex_alu$dut.u_core… → ibex_alu"""
    return module.split("\\")[1] if module.startswith("$paramod") else module.lstrip("\\").split("$")[0]


def place(attrs: dict) -> str:
    """源文件和行号"""
    m = re.match(r"([^|]*?):(\d+)", attrs.get("src", "").split("|")[-1])
    return f"{Path(m.group(1)).name}:{m.group(2)}" if m else ""


class Constants:
    """网表里只剩下数。状态和选择信号原来写的是名字，从源代码里把它们找回来"""

    def __init__(self, files: list[Path]):
        text = "\n".join(re.sub(r"//[^\n]*|/\*.*?\*/", "", f.read_text(encoding="utf-8", errors="replace"), flags=re.S) for f in files)
        self.params = {}                                       # 名字 → 数
        for body in re.findall(r"\blocalparam\b([^;]*);", text):
            for n, v in re.findall(r"(\w+)\s*=\s*(\d*\s*'\s*[bdh]\s*[0-9a-fA-F_]+|\d+)", body):
                self.params[n] = self.number(v)
        self.enums = {}                                        # 类型名 → [成员的名字和数]
        for body, name in re.findall(r"\btypedef\s+enum\b[^{]*\{([^}]*)\}\s*(\w+)\s*;", text):
            value, items = 0, []
            for item in filter(None, (x.strip() for x in body.split(","))):
                n, _, v = item.partition("=")
                value = self.number(v.strip()) if v else value
                items.append((n.strip(), value))
                value += 1
            self.enums[name] = items
        self.text = text

    @staticmethod
    def number(v: str) -> int:
        m = re.match(r"\d*\s*'\s*([bdh])\s*([0-9a-fA-F_]+)", v)
        return int(m.group(2).replace("_", ""), {"b": 2, "d": 10, "h": 16}[m.group(1)]) if m else int(v)

    def name(self, signal: str, value: int) -> str:
        """signal 等于 value，这个 value 在源代码里叫什么；找不到就是空字符串"""
        sig = signal.rsplit(".", 1)[-1]
        for n, v in self.params.items():                       # cpu_state 对 cpu_state_fetch
            if v == value and n.startswith(sig + "_"):
                return n
        for kind in re.findall(rf"\b(?:\w+::)?(\w+)\s+(?:\w+\s*,\s*)*{re.escape(sig)}\b", self.text):
            for n, v in self.enums.get(kind, []):
                if v == value:
                    return n
        return ""


class Module:
    names_of: Constants

    def __init__(self, name: str, data: dict):
        self.name, self.cells, self.nets, self.ports = name, data["cells"], data["netnames"], data["ports"]
        self.driver: dict[int, tuple[str, str, int]] = {}      # 这一位由哪个单元的哪个端口的第几位给出
        for cn, c in self.cells.items():
            for port, bits in c["connections"].items():
                if c["port_directions"].get(port) == "output":
                    for i, b in enumerate(bits):
                        if isinstance(b, int):
                            self.driver[b] = (cn, port, i)
        self.names: dict[tuple, str] = {}                      # 整个向量 → 名字
        self.where: dict[int, tuple[str, int]] = {}            # 一位 → (名字, 第几位)
        shown = [(n, d) for n, d in self.nets.items() if not d["hide_name"] and not n.startswith("$")]
        for n, d in sorted(shown, key=lambda x: (x[0].count("."), len(x[0]), x[0])):
            if any(isinstance(b, int) for b in d["bits"]):
                self.names.setdefault(tuple(d["bits"]), n)
            for i, b in enumerate(d["bits"]):
                if isinstance(b, int):
                    self.where.setdefault(b, (n, i))
        self.regs = {}                                         # 名字 → 触发器单元
        for cn, c in self.cells.items():
            if c["type"] in FF:
                q = tuple(c["connections"]["Q"])
                name_ = self.names.get(q) or self.text(q, 0)
                self.regs.setdefault(name_, []).append(cn)

    # ── 把一组位写成人看得懂的式子 ──
    # known 是已经知道成立的条件：多路选择器的选择信号在里面，就直接看被选中的那一边
    def text(self, bits, depth: int = 4, known=()) -> str:
        bits = tuple(bits)
        if all(b in ("0", "1", "x", "z") for b in bits):
            word = "".join(reversed(bits))
            if set(word) <= {"x", "z"}:
                return "随便（x）"
            return f"{len(bits)}'b{word}" if len(bits) <= 8 or "x" in word else f"{len(bits)}'h{int(word, 2):x}"
        got = self.names.get(bits) or self.slice_of(bits)
        if got:
            return got
        cell, lo = self.output_of(bits)
        if cell and depth > 0:
            c, n = self.cells[cell], len(bits)
            t, con = c["type"], c["connections"]
            whole = lo == 0 and n == len(self.out_bits(cell))
            if t == "$mux":
                a, b = con["A"][lo:lo + n], con["B"][lo:lo + n]
                s = self.text(con["S"], 3)
                if s in known or self.useless(a):
                    return self.text(b, depth, known)
                if self.useless(b):
                    return self.text(a, depth, known)
                return f"({s} ? {self.text(b, depth - 1, known)} : {self.text(a, depth - 1, known)})"
            if t == "$pmux":
                return f"（{place(c['attributes'])} 的多选一）"
            if t in ("$and", "$or", "$xor", "$not") or whole:
                part = (lambda port: con[port][lo:lo + n]) if not whole else (lambda port: con[port])
                if t in BINARY:
                    a, b = part("A"), part("B")
                    left, right = self.text(a, depth - 1, known), self.text(b, depth - 1, known)
                    if t in ("$eq", "$ne", "$eqx") and all(x in ("0", "1") for x in b):
                        right = self.names_of.name(left, int("".join(reversed(b)), 2)) or right
                    return f"({left} {BINARY[t]} {right})"
                if t in UNARY:
                    return f"{UNARY[t]}{self.text(part('A'), depth - 1, known)}"
            elif t in BINARY or t in UNARY:
                return f"{self.text(self.out_bits(cell), depth, known)}[{lo + n - 1}:{lo}]"
        # 几段拼起来的：从高位到低位，连续的并成一段
        parts, k = [], len(bits)
        while k > 0:
            j = k - 1
            while j > 0 and self.one_piece(bits[j - 1:k]):
                j -= 1
            if j == 0 and k == len(bits):
                break
            parts.append(self.text(bits[j:k], depth - 1, known) if depth > 0 else "…")
            k = j
        if parts and len(parts) <= 6:
            return "{" + ", ".join(parts) + "}"
        return "（一段组合逻辑）"

    def one_piece(self, bits) -> bool:
        return (all(b in ("0", "1", "x") for b in bits) or bits in self.names or bool(self.slice_of(bits)) or bool(self.output_of(bits)[0]))

    @staticmethod
    def useless(bits) -> bool:
        return all(b in ("x", "z") for b in bits)

    def out_bits(self, cell: str) -> tuple:
        c = self.cells[cell]
        return next(tuple(b) for p, b in c["connections"].items() if c["port_directions"].get(p) == "output")

    def slice_of(self, bits) -> str:
        first = self.where.get(bits[0]) if isinstance(bits[0], int) else None
        if not first:
            return ""
        n, lo = first
        d = self.nets[n]["bits"]
        if tuple(d[lo:lo + len(bits)]) != tuple(bits):
            return ""
        return n if len(bits) == len(d) else f"{n}[{lo}]" if len(bits) == 1 else f"{n}[{lo + len(bits) - 1}:{lo}]"

    def output_of(self, bits) -> tuple[str, int]:
        """这些位是不是同一个单元的输出里连续的一段：(单元, 从第几位开始)"""
        got = [self.driver.get(b) if isinstance(b, int) else None for b in bits]
        if got[0] and all(g and g[:2] == got[0][:2] and g[2] == got[0][2] + i for i, g in enumerate(got)):
            return got[0][0], got[0][2]
        return "", 0

    # ── 往回走：穿过多路选择器，把每一种可能列出来，优先级高的在前 ──
    def cases(self, bits, me=(), conds=(), at="", top=True) -> list[tuple[list[str], str, str]]:
        bits = tuple(bits)
        if self.useless(bits):                                 # 作者写了 'x：这种情况不会发生，或者结果没人用
            return []
        if bits == tuple(me):
            return [(list(conds), "保持不变", at)]
        const = all(isinstance(b, str) for b in bits)
        if not top and not const and bits in self.names:       # 走到了一个有名字的信号：到此为止，想接着往回走，再查它
            return [(list(conds), self.names[bits], at)]
        cell, lo = self.output_of(bits)
        c, n = self.cells.get(cell, {}), len(bits)
        if c.get("type") in ("$mux", "$pmux"):
            con, src, w = c["connections"], place(c["attributes"]), len(c["connections"]["A"])
            out = []
            for i, s in enumerate(con["S"]):
                when = self.text([s])
                if when == "1'b0":
                    continue
                more = conds if when in conds or when == "1'b1" else (*conds, when)
                out += self.cases(con["B"][i * w + lo:i * w + lo + n], me, more, src, False)
                if when in conds or when == "1'b1":            # 已经成立：后面的都轮不到
                    return out
            return out + self.cases(con["A"][lo:lo + n], me, conds, src, False)
        return [(list(conds), self.text(bits, 4, conds), at)]


def bare(text: str) -> str:
    """去掉最外面那层多余的括号"""
    if text.startswith("(") and text.endswith(")"):
        depth = 0
        for i, ch in enumerate(text):
            depth += (ch == "(") - (ch == ")")
            if depth == 0:
                return text[1:-1] if i == len(text) - 1 else text
    return text


DEPTH: dict[str, int] = {}                                     # 实例的路径 → 在第几层


def load(name: str) -> tuple[dict[str, Module], dict[str, str]]:
    Module.names_of = Constants(flow.sources(flow.core(name)))
    mods = {n: Module(n, d) for n, d in netlist(name).items()}
    paths = {}                                                 # 实例的路径 → 模块

    def walk(mod: str, path: str, depth: int = 0) -> None:
        paths[path], DEPTH[path] = mod, depth
        for cn, c in mods[mod].cells.items():
            if c["type"] in mods:
                walk(c["type"], f"{path}.{cn}" if path else cn, depth + 1)
    walk("dut", "")
    return mods, paths


def find(mods: dict[str, Module], paths: dict[str, str], want: str) -> tuple[str, Module, str]:
    """信号 → (实例的路径, 模块, 名字)"""
    head, _, sig = want.rpartition(".")
    hits = [(p, mods[m], sig) for p, m in paths.items() if sig in mods[m].nets
            and (not head or p == head or p.endswith("." + head) or plain(m) == head or plain(m).endswith("_" + head))]
    if not hits:
        near = sorted({f"{plain(m)}.{n}" for m in mods for n, d in mods[m].nets.items() if sig.lower() in n.lower() and not d["hide_name"]})
        sys.exit(f"没有 {want} 这个信号。" + (f"名字相近的：{'，'.join(near[:12])}" if near else ""))
    regs = [h for h in hits if sig in h[1].regs]
    hits = regs or hits
    if len({h[1].name for h in hits}) > 1:
        print(f"有 {len(hits)} 处叫这个名字，先看第一处；要看别的，在前面写上模块名：{'，'.join(plain(h[1].name) for h in hits)}")
    return hits[0]


def facts(names: list[str]) -> None:
    """只数我们这一份配置要编译的文件。代码行：去掉注释和空行"""
    print(f"{'':<10}{'文件':>4}{'代码行':>7}{'注释行':>7}{'断言':>6}{'参数':>6}")
    for name in names:
        files = [f for f in flow.sources(flow.core(name))[:len(SOURCES[CORES[name].src])] if "vendor" not in f.parts]
        code = notes = asserts = 0
        for f in files:
            text = f.read_text(encoding="utf-8", errors="replace")
            bare_ = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group().count("\n"), text, flags=re.S)
            bare_ = re.sub(r"//[^\n]*", "", bare_)
            code += sum(bool(t.strip()) for t in bare_.splitlines())
            notes += sum(bool(t.strip()) for t in text.splitlines()) - sum(bool(t.strip()) for t in bare_.splitlines())
            asserts += len(re.findall(r"(?:`ASSERT\w*|`ASSUME\w*|(?<!`)\bassert|(?<!`)\bassume)\s*(?:property\s*)?\(", bare_))
        top = {"pico": "picorv32", "serv": "serv_rf_top", "hazard3": "hazard3_config", "ibex": "ibex_top"}.get(name, "")
        src = next((f for f in [*files, *flow.HEADERS.get(CORES[name].src, []), *(d / "hazard3_config.vh" for d in flow.INCLUDE.get(CORES[name].src, []))]
                    if f.stem == top), None)
        n = "—"
        if src:
            text = re.sub(r"//[^\n]*|/\*.*?\*/", "", src.read_text(encoding="utf-8"), flags=re.S)
            head = text if src.suffix == ".vh" else text[text.index(f"module {top}"):].split(") (", 1)[0].split(")\n  (", 1)[0].split(")\n   (", 1)[0]
            n = str(len(re.findall(r"\bparameter\b", head)))
        print(f"{name:<10}{len(files):>5}{code:>9}{notes:>9}{asserts:>7}{n:>7}")


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if args[:1] == ["facts"]:
        facts(args[1:] or ["pico", "serv", "hazard3", "ibex", "vex"])
        return 0
    if len(args) < 2 or args[0] not in ("tree", "regs", "next", "uses"):
        print(__doc__)
        return 0 if len(sys.argv) < 2 or "-h" in sys.argv or "--help" in sys.argv else 2
    top = int(sys.argv[sys.argv.index("--n") + 1]) if "--n" in sys.argv else 20
    if "--n" in sys.argv:
        args.remove(str(top))
    cmd, name = args[:2]
    mods, paths = load(name)

    if cmd == "tree":
        def bits_of(m: Module) -> tuple[int, int]:
            ff = sum(len(m.cells[c]["connections"]["Q"]) for cells in m.regs.values() for c in cells)
            mem = [c["parameters"] for c in m.cells.values() if c["type"] in ("$mem_v2", "$mem")]
            return ff, sum(int(p["SIZE"], 2) * int(p["WIDTH"], 2) for p in mem) + memory_bits(name, m)
        total = 0
        for path, mod in paths.items():
            ff, mem = bits_of(mods[mod])
            total += ff
            label = "  " * DEPTH[path] + (path.rsplit(".", 1)[-1] + " : " if path else "") + plain(mod)
            print(f"{label:<58}{ff if ff else '':>6}" + (f"  + 数组 {mem} 位" if mem else ""))
        print(f"{'触发器合计':<53}{total:>6}")
    elif cmd == "regs":
        rows = []
        for path, mod in paths.items():
            m = mods[mod]
            if len(args) > 2 and args[2] not in (plain(mod), path.rsplit(".", 1)[-1]) and not plain(mod).endswith("_" + args[2]):
                continue
            for reg, cells in m.regs.items():
                width = sum(len(m.cells[c]["connections"]["Q"]) for c in cells)
                rows.append((-width, plain(mod), reg, place(m.nets[reg]["attributes"]) if reg in m.nets else place(m.cells[cells[0]]["attributes"])))
        for w, mod, reg, at in sorted(rows)[:top]:
            print(f"{-w:>4} 位  {mod + '.' + reg:<56} {at}")
        if len(rows) > top:
            print(f"（一共 {len(rows)} 个，这里是最宽的 {top} 个；--n 看更多）")
    elif cmd == "next":
        path, m, sig = find(mods, paths, args[2])
        bits = m.nets[sig]["bits"]
        cell = next((c for c in m.regs.get(sig, [])), "")
        print(f"{plain(m.name)}.{sig}（{len(bits)} 位，{place(m.nets[sig]['attributes'])}）" + ("在时钟沿变成：" if cell else "，组合逻辑，等于："))
        d = m.cells[cell]["connections"]["D"] if cell else bits
        rows = m.cases(d, bits if cell else ())
        c = m.cells.get(cell, {})
        if c.get("type") in ("$adff", "$adffe", "$aldff"):
            rst = m.text(c["connections"].get("ARST") or c["connections"]["ALOAD"])
            high = int(c["parameters"].get("ARST_POLARITY", "1"), 2)
            value = c["parameters"].get("ARST_VALUE")
            print(f"  {'异步复位：' + ('' if high else '!') + rst:<44} → {len(value)}'h{int(value, 2):x}" if value else f"  异步装载 {rst}")
        for conds, value, at in tidy(rows):
            when = " 而且 ".join(map(bare, conds)) if conds else "其余情况"
            print(f"  {when}\n      → {bare(value)}" + (f"    {at}" if at else ""))
    else:
        path, m, sig = find(mods, paths, args[2])
        mine = set(b for b in m.nets[sig]["bits"] if isinstance(b, int))
        seen = set()
        for cn, c in m.cells.items():
            for port, bits in c["connections"].items():
                if c["port_directions"].get(port) != "output" and mine & set(bits):
                    out = next((m.text(b, 0) for p, b in c["connections"].items() if c["port_directions"].get(p) == "output"), "")
                    line = f"{place(c['attributes']):<30} " + (f"实例 {cn} 的端口 {port}" if c["type"] in mods else f"{c['type'].lstrip('$')} → {out}")
                    if line not in seen:
                        seen.add(line)
        for line in sorted(seen):
            print("  " + line)
    return 0


def tidy(rows: list) -> list:
    """相邻两行的值一样、后一行的条件是前一行的一部分，前一行就是多余的"""
    out = []
    for conds, value, at in rows:
        while out and out[-1][1] == value and set(conds) <= set(out[-1][0]):
            out.pop()
        out.append((conds, value, at))
    return out


def memory_bits(name: str, m: Module) -> int:
    """proc 之后，数组还没有变成存储器单元，只在 memories 里有一笔"""
    data = MEMORIES.setdefault(name, {k: v.get("memories", {}) for k, v in netlist(name).items()})
    sizes = [int(x["width"]) * int(x["size"]) for x in data.get(m.name, {}).values()]
    return sum(s for s in sizes if s >= 256)                   # 再小的多半只是写成数组的几根线


MEMORIES: dict[str, dict] = {}

if __name__ == "__main__":
    sys.exit(main())
