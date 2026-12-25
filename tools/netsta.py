#!/usr/bin/env python3
"""一个小的静态时序分析器：读门级网表和 .lib，找出最慢的那条寄存器到寄存器的路径。

    python3 tools/netsta.py asic/build/alu__sky130_tt.net.json --pdk sky130 --corner tt
    python3 tools/netsta.py 网表.v --top synth_top --pdk ics55 --corner ss        （.v 先用 Yosys 转成 JSON）

算法和真正的时序工具相同，只是省掉了它们的大部分本事：
  · 从时钟和输入端口出发，按信号的流向一级一级往后推：每条时序弧用“输入转换时间、输出负载”查表插值；
    一根线有几个来源时，到达时间取最晚的，转换时间取最缓的；
  · 走到触发器的 D 脚就停，加上建立时间（也是查表），减去它的时钟晚到的时间，就是这条路需要的时钟周期。
没有算的：连线的电阻电容、时钟树、保持时间、锁存器借时间。时钟当成理想的：同时到达每个触发器，穿过时钟门控单元也不花时间（布局布线时，时钟树会把各处补齐）。
签核用的是 OpenSTA（“静态时序分析”一章）。同样的条件下比过十一份网表：sky130 上相差不到 2%，ICS55 上不到 3%；
IHP 的库自带一份连线负载的估计，OpenSTA 会用上，所以它那边长 5% 左右。最慢的几条路径长短很接近时，两边挑出来的可能不是同一条。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import libview  # noqa: E402
import pdks  # noqa: E402
from env import tool_env  # noqa: E402

RISE, FALL = 0, 1
SKIP = {"clear", "preset", "three_state_disable", "three_state_enable"}      # 异步复位、三态不算数据路径


def _seg(xs: list[float], x: float) -> int:
    i = 0
    while i < len(xs) - 2 and xs[i + 1] <= x:
        i += 1
    return i


def _at_load(t: dict, load: float) -> tuple[list[float], list[float]]:
    """把一张二维表在给定负载处切一刀，得到“转换时间 → 数值”的一条折线。"""
    xs, ys, rows = t["idx1"], t["idx2"], t["rows"]
    if not ys:
        return xs, rows[0]
    j = _seg(ys, load)
    f = (load - ys[j]) / (ys[j + 1] - ys[j]) if len(ys) > 1 else 0.0
    return xs, [r[j] + f * (r[j + 1] - r[j]) if len(r) > 1 else r[0] for r in rows]


def _on(line: tuple[list[float], list[float]], x: float) -> float:
    xs, v = line
    if len(xs) < 2:
        return v[0]
    i = _seg(xs, x)
    return v[i] + (v[i + 1] - v[i]) * (x - xs[i]) / (xs[i + 1] - xs[i])


def _in_edges(arc: dict, out: int) -> tuple[int, ...]:
    """输出往 out 方向跳，是由输入的哪个方向引起的。"""
    kind = arc["type"]
    if kind == "rising_edge":
        return (RISE,)
    if kind == "falling_edge":
        return (FALL,)
    if arc["sense"] == "positive_unate":
        return (out,)
    if arc["sense"] == "negative_unate":
        return (1 - out,)
    return (RISE, FALL)


class Net:
    __slots__ = ("cap", "sinks", "at", "slew", "back")

    def __init__(self):
        self.cap, self.sinks = 0.0, 0
        self.at, self.slew, self.back = [None, None], [0.0, 0.0], [None, None]      # 每个方向：最晚到达、最缓的转换时间、从哪儿来的


class Sta:
    def __init__(self, module: dict, lib: dict, p: dict, clock: str = "clk"):
        self.p, self.lib = p, {c["name"]: c for c in lib["cells"]}
        self.names: dict[int, str] = {}                  # 一根线可能有好几个名字：不要 ret（只给验证看的退休记录），剩下的取最短的
        rank = lambda s: (bool(re.search(r"(?:^|\.)ret\d*\b", s)), len(s))
        for n, w in module["netnames"].items():
            if w.get("hide_name"):
                continue
            for i, b in enumerate(w["bits"]):
                if isinstance(b, int):
                    s = f"{n}[{i}]" if len(w["bits"]) > 1 else n
                    if b not in self.names or rank(s) < rank(self.names[b]):
                        self.names[b] = s
        self.cells = [(n, self.lib[c["type"]], {k: b[0] for k, b in c["connections"].items() if b}) for n, c in module["cells"].items() if c["type"] in self.lib]
        self.net: dict[int, Net] = {}
        self.ports = module["ports"]
        self._load()
        self._run(clock)

    def _n(self, b: int) -> Net:
        if b not in self.net:
            self.net[b] = Net()
        return self.net[b]

    def _load(self) -> None:
        """每根线的负载：它接的每个输入脚的电容之和，输出端口再加约定的那一份。"""
        for _, c, k in self.cells:
            for pin in c["pins"]:
                b = k.get(pin["name"])
                if isinstance(b, int) and pin["direction"] == "input":
                    n = self._n(b)
                    n.cap += pin["capacitance"] or 0.0
                    n.sinks += 1
        for p in self.ports.values():
            if p["direction"] == "output":
                for b in p["bits"]:
                    if isinstance(b, int):
                        self._n(b).cap += self.p["load_ff"] / 1000

    def _run(self, clock: str) -> None:
        for name, p in self.ports.items():
            if p["direction"] == "input":
                for b in p["bits"]:
                    n = self._n(b)
                    n.at, n.slew = [0.0, 0.0], [self.p["slew"]] * 2
        # 每个单元等它的几个输入都算好了再算：先数清楚每个单元在等几根线
        arcs = [[a for a in c["arcs"] if a["type"] in libview.DELAY_TYPES and a["type"] not in SKIP] for _, c, _ in self.cells]
        driven = {k[a["pin"]] for (_, _, k), al in zip(self.cells, arcs) for a in al if isinstance(k.get(a["pin"]), int)}
        wait, users = [], {}
        for i, ((_, _, k), al) in enumerate(zip(self.cells, arcs)):
            need = {k.get(a["related_pin"]) for a in al} & driven
            wait.append(len(need))
            for b in need:
                users.setdefault(b, []).append(i)
        todo, done = [i for i, w in enumerate(wait) if w == 0], 0
        while todo:
            i = todo.pop()
            done += 1
            outs = self._cell(i, arcs[i])
            for b in outs:
                for u in users.get(b, ()):
                    wait[u] -= 1
                    if wait[u] == 0:
                        todo.append(u)
        self.loops = len(self.cells) - done                      # 组合环里的单元永远等不齐

    def _cell(self, i: int, arcs: list[dict]) -> set[int]:
        k, outs, gate = self.cells[i][2], set(), self.cells[i][1]["kind"] == "cg"
        for a in arcs:
            b, s = k.get(a["pin"]), k.get(a["related_pin"])
            if not isinstance(b, int):
                continue
            outs.add(b)
            if not isinstance(s, int) or s not in self.net:
                continue
            if gate:                                    # 时钟门控：门控后的时钟照样当成理想时钟
                self._n(b).at, self._n(b).slew = [0.0, 0.0], [self.p["slew"]] * 2
                continue
            src, dst = self.net[s], self._n(b)
            for out, (dt, tt) in enumerate((("cell_rise", "rise_transition"), ("cell_fall", "fall_transition"))):
                if dt not in a["tables"]:
                    continue
                d = _at_load(a["tables"][dt], dst.cap)
                t = _at_load(a["tables"][tt], dst.cap) if tt in a["tables"] else None
                for e in _in_edges(a, out):
                    if src.at[e] is None:
                        continue
                    late = src.at[e] + _on(d, src.slew[e])
                    if t:
                        dst.slew[out] = max(dst.slew[out], _on(t, src.slew[e]))
                    if dst.at[out] is None or late > dst.at[out]:
                        dst.at[out], dst.back[out] = late, (i, a["related_pin"], a["pin"], s, e)
        return outs

    def reg_name(self, inst: str, c: dict, k: dict) -> str:
        """触发器叫什么：看它的输出接在哪个寄存器上。"""
        q = next((k[p["name"]] for p in c["pins"] if p["direction"] == "output" and isinstance(k.get(p["name"]), int)), None)
        return self.names.get(q) or re.sub(r"_reg$", "", inst)

    def endpoints(self) -> list[dict]:
        """每个终点（触发器的数据脚、输出端口）需要多长的时钟周期，从长到短。单位 ps。"""
        out = []
        for name, p in self.ports.items():
            if p["direction"] == "output":
                for i, b in enumerate(p["bits"]):
                    n = self.net.get(b) if isinstance(b, int) else None
                    if n and any(x is not None for x in n.at):
                        e = max((RISE, FALL), key=lambda q: -1e9 if n.at[q] is None else n.at[q])
                        out.append({"to": f"{name}[{i}]" if len(p["bits"]) > 1 else name, "pin": "", "need": 1000 * n.at[e], "setup": 0.0, "late": 0.0, "net": b, "edge": e})
        for inst, c, k in self.cells:
            worst = None
            for a in c["arcs"]:
                if not a["type"].startswith("setup") or not isinstance(k.get(a["pin"]), int):
                    continue
                d, ck = self.net.get(k[a["pin"]]), self.net.get(k.get(a["related_pin"]))
                if not d or not ck:
                    continue
                q = RISE if a["type"].endswith("rising") else FALL
                for e, tab in ((RISE, "rise_constraint"), (FALL, "fall_constraint")):
                    t = a["tables"].get(tab)
                    if t is None or d.at[e] is None or ck.at[q] is None:
                        continue
                    first = "related" in (t.get("var1") or "related")
                    setup = libview.lookup(t, ck.slew[q] if first else d.slew[e], d.slew[e] if first else ck.slew[q])
                    need = 1000 * (d.at[e] + setup - ck.at[q])
                    if worst is None or need > worst["need"]:
                        worst = {"to": self.reg_name(inst, c, k), "pin": a["pin"], "need": need, "setup": 1000 * setup, "late": 1000 * ck.at[q], "net": k[a["pin"]], "edge": e}
            if worst:
                out.append(worst)
        return sorted(out, key=lambda x: -x["need"])

    def path(self, end: dict) -> dict:
        """从终点往回走，直到输入端口或时钟。steps 里每一级一项，从起点往后排。"""
        b, e, steps, start = end["net"], end["edge"], [], ""
        while True:
            n = self.net[b]
            back = n.back[e]
            if back is None:
                start = start or self.names.get(b, "?")
                break
            i, pin, out, s, se = back
            inst, c, pins = self.cells[i]
            src = self.net[s]
            seq = c["kind"] in ("ff", "latch", "cg")
            steps.append({"cell": c["short"], "inst": inst, "in": pin, "out": out, "edge": "↑↓"[e], "load_ff": 1000 * n.cap, "fanout": n.sinks, "slew_ps": 1000 * n.slew[e],
                          "at_ps": 1000 * n.at[e], "step_ps": 1000 * (n.at[e] - src.at[se]), "net": self.names.get(b, ""), "seq": seq})
            if c["kind"] in ("ff", "latch") and not start and any(p["name"] == pin and p["clock"] for p in c["pins"]):
                start = self.reg_name(inst, c, pins)
            b, e = s, se
        steps.reverse()
        return {"from": start, "to": end["to"], "need_ps": end["need"], "setup_ps": end["setup"], "late_ps": end["late"], "steps": steps, "levels": sum(not s["seq"] for s in steps),
                "tcq_ps": sum(s["step_ps"] for s in steps if s["seq"]), "logic_ps": sum(s["step_ps"] for s in steps if not s["seq"])}


def analyze(module: dict, lib: dict, p: dict) -> dict:
    s = Sta(module, lib, p)
    ends = s.endpoints()
    if not ends:
        return {"path": None, "endpoints": 0, "loops": s.loops}
    return {"path": s.path(ends[0]), "endpoints": len(ends), "loops": s.loops, "worst": [{"to": e["to"], "need_ps": e["need"]} for e in ends[:20]]}


def show(r: dict) -> str:
    q = r["path"]
    if not q:
        return "没有找到时序路径"
    out = [f"最慢的路径：{q['from']} → {q['to']}，{q['levels']} 级组合单元", "", f"  {'':4}{'单元':<10}{'输出带':>7}{'这一级':>8}{'累计':>8}   到哪根线"]
    for i, s in enumerate(q["steps"], 1):
        out.append(f"  {i:>3}  {s['cell'] + ' ' + s['edge']:<14}{s['load_ff']:7.1f} fF{s['step_ps']:7.0f} ps{s['at_ps']:7.0f} ps   {s['net']}")
    out.append("")
    out.append(budget(q) + "（没有算连线和时钟树）")
    return "\n".join(out)


def budget(q: dict) -> str:
    """时钟到输出 335 + 组合逻辑 9558 + 建立时间 119 = 10012 ps，时钟周期至少 10.01 ns，约 100 MHz"""
    parts = [f"{name} {v:.0f}" for name, v in (("时钟到输出", q["tcq_ps"]), ("组合逻辑", q["logic_ps"]), ("建立时间", q["setup_ps"])) if abs(v) > 0.5]
    return " + ".join(parts) + (f" − 终点的时钟晚到 {q['late_ps']:.0f}" if q["late_ps"] > 0.5 else "") + (f" = {q['need_ps']:.0f}" if len(parts) > 1 else "") \
        + f" ps，时钟周期至少 {q['need_ps'] / 1000:.2f} ns，约 {1e6 / q['need_ps']:.0f} MHz"


def read(netlist: Path, lib_path: Path, top: str | None = None) -> dict:
    """门级网表（.v 或 Yosys 的 JSON）→ 顶层模块的内容。"""
    if netlist.suffix == ".json":
        mods = json.loads(netlist.read_text(encoding="utf-8"))["modules"]
    else:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "net.json"
            r = subprocess.run(["yosys", "-q", "-p", f"read_liberty -lib -ignore_miss_func {lib_path}; read_verilog {netlist.resolve()}; hierarchy {'-top ' + top if top else '-auto-top'}; write_json {out}"],
                               env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True)
            if r.returncode:
                sys.exit((r.stdout + r.stderr)[-800:])
            mods = json.loads(out.read_text(encoding="utf-8"))["modules"]
    return next(m for m in mods.values() if int(str(m["attributes"].get("top", "0")), 2))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("netlist", type=Path)
    ap.add_argument("--top")
    ap.add_argument("--pdk", default="sky130", choices=sorted(pdks.PDKS))
    ap.add_argument("--corner", default="tt")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    p = libview.P = pdks.get(a.pdk)
    lib_path = pdks.corner_file(p, a.corner)
    r = analyze(read(a.netlist, lib_path, a.top), libview.load(lib_path), p)
    print(json.dumps(r, ensure_ascii=False) if a.json else show(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
