"""网表：读 Yosys 写出的 JSON，排好计算的次序，一次算很多组输入。

一根线的值是一个 Python 整数，第 k 位就是“加上第 k 组输入时，这根线是 0 还是 1”。
Python 的整数没有位数限制，所以一次算 1 组和一次算 2048 组，写法完全一样，只是数更长。

触发器在这里不占时间：它的输出当作一个输入，它下一个周期要存的值当作一个输出。
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.append(str(ROOT / "tools"))
from env import tool_env  # noqa: E402

os.environ.update(tool_env())           # 之后启动的 yosys、iverilog、yices-sat 都用课程自带的那一份
LIB = ROOT / ".tools/pdk/sky130_fd_sc_hd/timing/sky130_fd_sc_hd__tt_025C_1v80.lib"
PREFIX = "sky130_fd_sc_hd__"

# Yosys 自带的通用门
GENERIC = {
    "$_NOT_": "!A", "$_BUF_": "A", "$_AND_": "A&B", "$_OR_": "A|B", "$_XOR_": "A^B", "$_NAND_": "!(A&B)", "$_NOR_": "!(A|B)",
    "$_XNOR_": "!(A^B)", "$_ANDNOT_": "A&!B", "$_ORNOT_": "A|!B", "$_MUX_": "(B&S)|(A&!S)",
}


def read_liberty(path: Path = LIB) -> dict[str, dict]:
    """从 Liberty 里只取这几样：面积、漏电、输出引脚的逻辑功能、触发器的 next_state。"""
    if not path.exists():
        raise SystemExit("还没有工艺库：在课程根目录运行 python3 tools/setup.py --pdk")
    cells: dict[str, dict] = {}
    cell = pin = None
    depth = 0
    for line in path.open(encoding="utf-8"):
        t = line.strip()
        if depth == 1 and t.startswith("cell ("):
            cell = {"in": [], "out": {}, "next": None, "area": 0.0, "leak": 0.0}
            cells[t.split('"')[1]] = cell
        elif depth == 2 and t.startswith("pin ("):
            pin = t.split('"')[1]
        elif depth == 2 and t.startswith("area :"):
            cell["area"] = float(t[6:].rstrip(";"))
        elif depth == 2 and t.startswith("cell_leakage_power :"):
            cell["leak"] = float(t.split(":")[1].rstrip(";"))
        elif depth == 3 and t.startswith("direction :") and '"input"' in t:
            cell["in"].append(pin)
        elif depth == 3 and t.startswith("function :"):
            cell["out"][pin] = t.split('"')[1]
        elif depth == 3 and t.startswith("next_state :"):
            cell["next"] = t.split('"')[1]
        depth += t.count("{") - t.count("}")
    return cells


def compile_fn(expr: str, args: list[str]):
    """'(!A1&!B1) | (!A2&!B1)' → 一个 Python 函数。& | ^ ~ 对很长的整数逐位生效。"""
    body = expr.replace("!", "~") if expr not in ("0", "1") else {"0": "0", "1": "-1"}[expr]
    fn = eval(f"lambda {', '.join(args)}: {body}")            # noqa: S307 - 式子来自工艺库文件
    fn.text, fn.args = body, args
    return fn


class Netlist:
    """ins[g]、out[g]、fn[g] 是第 g 个门的输入线、输出线和函数；g 从小到大就是可以计算的次序。"""

    def __init__(self, path: str | Path, lib: dict | None = None):
        mods = json.loads(Path(path).read_text(encoding="utf-8"))["modules"]
        top = next(m for m in mods if mods[m].get("cells") and "blackbox" not in mods[m].get("attributes", {}))
        mod = mods[top]
        self.top, self.cells = top, mod["cells"]
        self.lib = lib if lib is not None else {}
        if any(c["type"].startswith(PREFIX) for c in self.cells.values()) and not self.lib:
            self.lib = read_liberty()
        self.ids: dict = {"0": 0, "1": 1, "x": 0}               # 0 号线恒为 0，1 号线恒为 1
        self.name = ["恒 0", "恒 1"]
        self.pi: list[tuple[str, int]] = []                     # 输入引脚：（名字，线）
        self.po: list[tuple[str, int]] = []                     # 输出引脚
        self.ff: list[tuple[str, int, int]] = []                # 触发器：（名字，存着的值，下一个值）
        self.clocks: set[int] = set()
        self.inner: set[int] = set()                            # 单元内部的线，不算在故障清单里
        self.qpin: dict[int, str] = {}                          # 触发器的输出线 → 哪个单元
        self._names(mod)
        raw = []
        for cname, c in sorted(self.cells.items(), key=lambda kv: natural(kv[0])):
            raw += self._cell(cname, c)
        self._order(raw)
        for port, p in mod["ports"].items():
            for k, b in enumerate(p["bits"]):
                nm = port if len(p["bits"]) == 1 else f"{port}[{k}]"
                if p["direction"] == "output":
                    self.po.append((nm, self._net(b)))
                elif self._net(b) not in self.clocks:
                    self.pi.append((nm, self._net(b)))
        self.sources = [n for _, n in self.pi] + [q for _, q, _ in self.ff]           # 能直接给值的线
        self.observe = [n for _, n in self.po] + [d for _, _, d in self.ff]           # 能直接看到的线
        self.src_name = [nm for nm, _ in self.pi] + [nm for nm, _, _ in self.ff]
        self.obs_name = [nm for nm, _ in self.po] + [nm for nm, _, _ in self.ff]
        self.driver = {n: g for g, n in enumerate(self.out)}                          # 每根线由哪个门驱动
        self.loads: list[list[tuple[int, int]]] = [[] for _ in self.name]             # 每根线通到（哪个门，第几个引脚）
        for g, pins in enumerate(self.ins):
            for k, n in enumerate(pins):
                self.loads[n].append((g, k))

    # ── 读入 ──
    def _names(self, mod: dict) -> None:
        self.best: dict = {}
        for nm, v in sorted(mod["netnames"].items(), key=lambda kv: (kv[1]["hide_name"], len(kv[0]))):
            for k, b in enumerate(v["bits"]):
                self.best.setdefault(b, nm if len(v["bits"]) == 1 else f"{nm}[{k}]")

    def _net(self, bit) -> int:
        if bit not in self.ids:
            self.ids[bit] = len(self.name)
            self.name.append(self.best.get(bit, f"w{bit}"))
        return self.ids[bit]

    def _new(self, name: str) -> int:
        self.name.append(name)
        return len(self.name) - 1

    def _cell(self, cname: str, c: dict) -> list:
        """一个单元 → 一个（名字，型号，输入线，引脚名，输出线，函数）。触发器变成“算下一个值”的门。"""
        typ, con = c["type"], {p: self._net(b[0]) for p, b in c["connections"].items() if b}
        if typ in GENERIC:
            pins = [p for p in ("A", "B", "S") if p in con]
            return [(cname, typ, [con[p] for p in pins], pins, con["Y"], compile_fn(GENERIC[typ], pins))]
        if typ not in self.lib:
            raise SystemExit(f"不认识的单元 {typ}（{cname}）")
        cell = self.lib[typ]
        if cell["next"]:
            q = con["Q"]
            self.clocks.add(con["CLK"])
            nxt = self._new(f"{self.name[q]}.next")
            self.inner.add(nxt)
            self.qpin[q] = cname
            pins = [p for p in cell["in"] if p in con and re.search(rf"\b{p}\b", cell["next"])]
            if not re.search(r"\bIQ\b", cell["next"]):
                self.ff.append((self.name[q], q, nxt))
                return [(cname, typ, [con[p] for p in pins], pins, nxt, compile_fn(cell["next"], pins))]
            # 带使能的触发器自己记着旧值：里面存的 IQ 和引脚 Q 分成两根线，这样 Q 断了，存的值不受影响
            iq = self._new(f"{self.name[q]}.IQ")
            self.inner.add(iq)
            self.ff.append((self.name[q], iq, nxt))
            args = pins + ["IQ"]
            return [(cname, typ, [con[p] for p in pins] + [iq], args, nxt, compile_fn(cell["next"], args)),
                    (cname, "Q", [iq], ["IQ"], q, compile_fn("IQ", ["IQ"]))]
        used = [p for p in cell["out"] if p in con]
        if len(used) > 1 and cell["in"]:
            raise SystemExit(f"{cname}：{typ} 用了两个输出，这里没有写这种情况")
        return [(cname, typ, [con[p] for p in cell["in"]], cell["in"], con[pin], compile_fn(cell["out"][pin], cell["in"])) for pin in used]

    def _order(self, raw: list) -> None:
        """排次序：一个门要等它的每一根输入线都有了值，才轮到它。"""
        driver = {g[4]: i for i, g in enumerate(raw)}
        self.gname, self.gtype, self.ins, self.pins, self.out, self.fn = [], [], [], [], [], []
        state = [0] * len(raw)
        for start in range(len(raw)):
            stack = [start]
            while stack:
                i = stack[-1]
                if state[i] == 2:
                    stack.pop()
                    continue
                wait = [driver[n] for n in raw[i][2] if n in driver and state[driver[n]] != 2]
                if state[i] == 1 and wait:
                    raise SystemExit(f"组合逻辑绕成了环：{raw[i][0]}")
                state[i] = 1
                if wait:
                    stack += wait
                    continue
                state[i] = 2
                stack.pop()
                for box, v in zip((self.gname, self.gtype, self.ins, self.pins, self.out, self.fn), raw[i]):
                    box.append(v)

    # ── 计算 ──
    def simulate(self, given: list[int], mask: int) -> list[int]:
        """given：每个 sources 的值（很多组输入排成一个整数）；mask：有几组就有几个 1。返回每根线的值。"""
        val = [0] * len(self.name)
        val[1] = mask
        for n, v in zip(self.sources, given):
            val[n] = v
        for g in range(len(self.fn)):
            val[self.out[g]] = self.fn[g](*[val[n] for n in self.ins[g]]) & mask
        return val

    def outpin(self, g: int) -> str:
        """第 g 个门的输出引脚叫什么（Y、X 还是 Q）。"""
        t = self.gtype[g]
        return "Q" if t == "Q" else "Y" if t in GENERIC else next(iter(self.lib[t]["out"]))

    @property
    def area(self) -> float:
        return sum(self.lib[c["type"]]["area"] for c in self.cells.values() if c["type"] in self.lib)


def natural(s: str) -> list:
    """g2 排在 g10 前面。"""
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s)]


if __name__ == "__main__":
    print(f"工艺库里有 {len(read_liberty())} 个单元")        # 没有安装的话，这里会说明怎样安装
