"""Check the pure `model` part of the page widgets against independent Python code.

    python3 -B tools/tests/test_widgets.py

The widgets run in the reader's browser, so a wrong model would show wrong facts on a page.
Each model is evaluated with node (tools/tests/widget_runner.js) and compared with a reference:
  rvdecode   decode(word).asm / .name / .imm   ↔   tools/rvsim.py (disasm, mnemonic, fields)
  bits       the 8-bit operations              ↔   Python integer arithmetic
  latchlab   settle / step on the three latches ↔ a unit-delay simulator of labs/c00_logic/*.sv (gate level)
                                               and what a latch / flip-flop is meant to do (functional)
"""
from __future__ import annotations

import itertools
import json
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "book"))
import rvasm  # noqa: E402
import rvsim  # noqa: E402
from env import tool_env  # noqa: E402

checks = 0
failures: list[str] = []


def check(cond: bool, what: str) -> None:
    global checks
    checks += 1
    if not cond:
        failures.append(what)


def node(widget: str, calls: list) -> list:
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(calls, f)
    out = subprocess.run(["node", str(ROOT / "tools" / "tests" / "widget_runner.js"), str(ROOT / "src" / "widgets" / f"{widget}.js"), widget, f.name],
                         capture_output=True, text=True, env=tool_env())
    Path(f.name).unlink()
    if out.returncode:
        raise SystemExit(f"node {widget}: {out.stderr[-800:]}")
    return json.loads(out.stdout)


def rvdecode() -> None:
    rng = random.Random(9)
    words = [0x0000_0013, 0x0010_0073, 0x0000_0073, 0x3020_0073, 0x1050_0073, 0x0000_0000, 0xFFFF_FFFF, 0xFE53_5CE3, 0x0000_000F]
    words += [rng.getrandbits(32) for _ in range(3000)]
    words += [rng.getrandbits(32) | 3 for _ in range(3000)]
    regs = rvsim.ABI
    for mn, (syntax, *_r) in rvasm.OPCODES.items():                 # valid instructions of every kind
        for _ in range(80):
            r = lambda: rng.choice(regs)                             # noqa: E731
            i12 = rng.randrange(-2048, 2048)
            text = {"R": f"{mn} {r()}, {r()}, {r()}", "I": f"{mn} {r()}, {r()}, {i12}", "SH": f"{mn} {r()}, {r()}, {rng.randrange(32)}",
                    "L": f"{mn} {r()}, {i12}({r()})", "S": f"{mn} {r()}, {i12}({r()})",
                    "B": f"{mn} {r()}, {r()}, {0x2000 + (rng.randrange(-4096, 4096) & ~3)}", "U": f"{mn} {r()}, {rng.randrange(1 << 20)}",
                    "J": f"{mn} {r()}, {0x100000 + (rng.randrange(-(1 << 20), 1 << 20) & ~3)}",
                    "CSR": f"{mn} {r()}, {rng.choice(list(rvasm.CSRS))}, {r()}", "CSRI": f"{mn} {r()}, 0x{rng.randrange(4096):x}, {rng.randrange(32)}",
                    "SYS": mn}.get(syntax)
            if text:
                words.append(rvasm.encode_one(text, 0x2000 if syntax == "B" else 0x100000 if syntax == "J" else 0))
    got = node("rvdecode", [["decode", [w]] for w in words])
    for w, g in zip(words, got):
        name = rvsim.mnemonic(w)
        check(g["asm"] == rvsim.disasm(w), f"rvdecode {w:08x}: JS {g['asm']!r}  Python {rvsim.disasm(w)!r}")
        check(g["name"] == name and g["ok"] == (name is not None), f"rvdecode {w:08x}: name {g['name']} vs {name}")
        covered = sorted(b for hi, lo, *_ in g["groups"] for b in range(lo, hi + 1))
        check(covered == list(range(32)), f"rvdecode {w:08x}: the field groups do not cover bits 31..0 exactly once")
        if name is not None and g["imm"] is not None:
            f = rvsim.fields(w)
            want = {"U": f.imm_u, "J": f.imm_j, "B": f.imm_b, "S": f.imm_s, "I": f.imm_i, "SH": f.rs2}[g["fmt"]]
            check(g["imm"] == want, f"rvdecode {w:08x}: imm {g['imm']} vs {want}")


def bits() -> None:
    def signed(v):
        return v - 256 if v >= 128 else v

    ops = {"inc": lambda v: (v + 1) & 255, "dec": lambda v: (v - 1) & 255, "not": lambda v: ~v & 255, "neg": lambda v: -v & 255,
           "shl": lambda v: (v << 1) & 255, "srl": lambda v: v >> 1, "sra": lambda v: (signed(v) >> 1) & 255}
    calls = [[op, [v]] for op in ops for v in range(256)]
    got = node("bits", calls)
    for (op, (v,)), g in zip(calls, got):
        check(g[0] == ops[op](v), f"bits {op}({v}) = {g[0]}, want {ops[op](v)}")
    got = node("bits", [["signed", [v]] for v in range(256)])
    for v, g in enumerate(got):
        check(g == signed(v), f"bits signed({v}) = {g}")


def dptrace() -> None:
    """The names the widget lights up must exist in the datapath figure, and a few facts must hold."""
    import re

    import rvctrl
    sys.path.insert(0, str(ROOT / "src"))
    from figs import c10                                               # the figure is the source of the names
    svg = c10.datapath().svg()
    wires, blocks = set(re.findall(r'data-w="(\w+)"', svg)), set(re.findall(r'data-b="(\w+)"', svg))
    words = [w for w in rvasm.assemble((ROOT / "cpu" / "prog" / "kinds.s").read_text()).words]
    regs = rvsim.ABI
    rows = []
    for w in words:                                                    # control signals by an independent route: the ISS decoder
        name = rvsim.mnemonic(w)
        f = rvsim.fields(w)
        rows.append({"asm": rvsim.disasm(w), "name": name,
                     "reg_we": int(name not in ("sw", "sb", "sh", "ebreak") and f.opcode != rvsim.OP_BRANCH),
                     "a_sel": 1 if f.opcode in (rvsim.OP_BRANCH, rvsim.OP_JAL, rvsim.OP_AUIPC) else 2 if f.opcode == rvsim.OP_LUI else 0,
                     "b_sel": 0 if f.opcode == rvsim.OP_REG else 1, "alu_op": 0,
                     "wb_sel": 1 if f.opcode == rvsim.OP_LOAD else 2 if f.opcode in (rvsim.OP_JAL, rvsim.OP_JALR) else 0,
                     "mem_re": int(f.opcode == rvsim.OP_LOAD), "mem_we": int(f.opcode == rvsim.OP_STORE),
                     "branch": int(f.opcode == rvsim.OP_BRANCH), "jump": int(f.opcode in (rvsim.OP_JAL, rvsim.OP_JALR)),
                     "jalr": int(f.opcode == rvsim.OP_JALR), "halt": int(name == "ebreak"), "illegal": 0})
    got = node("dptrace", [["active", [r]] for r in rows])
    for r, g in zip(rows, got):
        check(set(g["wires"]) <= wires, f"dptrace {r['asm']}: unknown wires {set(g['wires']) - wires}")
        check(set(g["blocks"]) <= blocks, f"dptrace {r['asm']}: unknown blocks {set(g['blocks']) - blocks}")
        w = set(g["wires"])
        check(("dmem_wb" in w) == (r["name"] == "lw"), f"dptrace {r['asm']}: dmem_wb")
        check(("rs2_dmem" in w) == (r["name"] == "sw"), f"dptrace {r['asm']}: rs2_dmem")
        check(("wb" in w) == bool(r["reg_we"]) or r["halt"], f"dptrace {r['asm']}: wb")
        check(("target" in w) == bool(r["branch"] or r["jump"]), f"dptrace {r['asm']}: target")
        check(("pc_a" in w) == (r["a_sel"] == 1 and not r["halt"]), f"dptrace {r['asm']}: pc_a")
        check(("imm" in w) == (r["b_sel"] == 1 and not r["halt"]), f"dptrace {r['asm']}: imm")
    check(len(rows) == 12 and regs[0] == "zero", "dptrace: kinds.s should have 12 instructions")
    _ = rvctrl


# ── latchlab ──
# The gate-level reference reads the netlists from the lab's .sv files and simulates them with unit delay:
# every gate is evaluated from the previous step's values; an x input is tried as 0 and as 1 and the
# output is x only if the two give different answers (so nand(0, x) = 1, nor(1, x) = 0, not x = x).
LATCH_SV = {"sr": "sr_latch", "dlatch": "d_latch", "dff": "dff_ms"}
LATCH_NAMES = {"dff": {"master.dn": "m_dn", "master.sn": "m_sn", "master.rn": "m_rn", "master.qn": "mn",   # .sv → widget
                       "slave.dn": "s_dn", "slave.sn": "s_sn", "slave.rn": "s_rn"}}
LATCH_CAP = 40
BOOL_GATES = {"not": lambda a: not a[0], "nand": lambda a: not all(a), "nor": lambda a: not any(a)}


def sv_modules() -> dict:
    """module name → (input ports, [(kind, instance, argument text)]) from the three .sv files."""
    mods = {}
    for f in ("sr_latch", "d_latch", "dff_ms"):
        text = re.sub(r"//[^\n]*", "", (ROOT / "labs" / "c00_logic" / f"{f}.sv").read_text())
        for m in re.finditer(r"\bmodule\s+(\w+)\s*\((.*?)\);(.*?)\bendmodule", text, re.S):
            ins = re.findall(r"\binput\s+(?:logic\s+|wire\s+)?(\w+)", m.group(2))
            items = re.findall(r"(\w+)\s+(?:#\d+\s+)?(\w+)\s*\(((?:[^()]|\([^()]*\))*)\)\s*;", m.group(3))
            mods[m.group(1)] = (ins, items)
    return mods


def sv_flatten(mods: dict, mod: str, prefix: str = "", conn: dict | None = None) -> list:
    """[(output net, gate kind, [input nets])] with hierarchical names (master.sn); unconnected ports stay internal nets."""
    conn = conn or {}
    net = lambda n: conn.get(n) or prefix + n                                         # noqa: E731
    gates = []
    for kind, inst, args in mods[mod][1]:
        if kind in BOOL_GATES:
            a = [x.strip() for x in args.split(",")]
            gates.append((net(a[0]), kind, [net(x) for x in a[1:]]))
        else:
            sub = {p: (net(c) if c else None) for p, c in re.findall(r"\.(\w+)\s*\(\s*(\w*)\s*\)", args)}
            gates += sv_flatten(mods, kind, prefix + inst + ".", sub)
    return gates


def gate3(kind: str, vals: list):
    outs = {int(BOOL_GATES[kind](c)) for c in itertools.product(*[(0, 1) if v == "x" else (v,) for v in vals])}
    return outs.pop() if len(outs) == 1 else "x"


def ref_step(gates: list, state: dict, inp: dict) -> dict:
    return {o: gate3(k, [inp[i] if i in inp else state[i] for i in ins]) for o, k, ins in gates}


def ref_settle(gates: list, state: dict, inp: dict):
    for n in range(LATCH_CAP):
        nxt = ref_step(gates, state, inp)
        if nxt == state:
            return state, n, False
        state = nxt
    return state, LATCH_CAP, True


def latch_run(seqs: list) -> list:
    """seqs = [(circuit, [inputs, …])]: each sequence starts from power-up (all x); the state the JS settle()
    returns is passed into the next settle() of the same sequence. All sequences advance together, one node call per step."""
    states = [None] * len(seqs)
    out = [[] for _ in seqs]
    for t in range(max(len(s) for _, s in seqs)):
        idx = [i for i, (_, s) in enumerate(seqs) if t < len(s)]
        calls = []
        for i in idx:
            name, seq = seqs[i]
            if states[i] is None:
                states[i] = {LATCH_NAMES.get(name, {}).get(n, n): "x" for n, _, _ in LATCH_NETLIST[name]}
            calls.append(["settle", [name, states[i], seq[t]]])
        for i, g in zip(idx, node("latchlab", calls)):
            out[i].append(g)
            states[i] = g["state"]
    return out


LATCH_NETLIST: dict = {}


def latchlab() -> None:
    mods = sv_modules()
    ins = {}
    for name, mod in LATCH_SV.items():
        LATCH_NETLIST[name] = sv_flatten(mods, mod)
        ins[name] = mods[mod][0]
    rng = random.Random(23)
    js = lambda name, st: {LATCH_NAMES.get(name, {}).get(n, n): v for n, v in st.items()}            # noqa: E731
    vec = lambda name, inp: "".join(str(inp[k]) for k in ins[name])                                   # noqa: E731
    seqs, kinds = [], []

    # 1. gate level: random full input vectors, from power-up
    for name in LATCH_SV:
        for _ in range(300):
            seqs.append((name, [{k: rng.randrange(2) for k in ins[name]} for _ in range(30)]))
            kinds.append("gate")
    # 2. functional: one input changes per assignment; sr never gets s = r = 1
    for name in LATCH_SV:
        for _ in range(300):
            first = {k: rng.randrange(2) for k in ins[name]}
            while name == "sr" and first["s"] == first["r"] == 1:
                first = {k: rng.randrange(2) for k in ins[name]}
            seq = [first]
            while len(seq) < 30:
                nxt = dict(seq[-1])
                k = rng.choice(ins[name])
                nxt[k] ^= 1
                if name == "sr" and nxt["s"] == nxt["r"] == 1:
                    continue
                seq.append(nxt)
            seqs.append((name, seq))
            kinds.append("func")
    # 3. sr: s = r = 1 from power-up / after set / after reset / after hold, then both released at once
    for pre in ([], [{"s": 1, "r": 0}], [{"s": 0, "r": 1}], [{"s": 0, "r": 0}]):
        seqs.append(("sr", pre + [{"s": 1, "r": 1}, {"s": 0, "r": 0}]))
        kinds.append("special")

    got = latch_run(seqs)
    for (name, seq), kind, res in zip(seqs, kinds, got):
        gates = LATCH_NETLIST[name]
        if kind == "gate":
            st = {n: "x" for n, _, _ in gates}
            for t, (inp, g) in enumerate(zip(seq, res)):
                st, n, osc = ref_settle(gates, st, inp)
                want = js(name, st)
                where = f"latchlab {name} gate after {' '.join(vec(name, i) for i in seq[:t + 1])}"
                gs = g["state"]
                diff = sorted(k for k in set(want) | set(gs) if want.get(k) != gs.get(k))
                check(not diff, f"{where}: nets " + ", ".join(f"{k} JS {gs.get(k)} ref {want.get(k)}" for k in diff))
                check(g["steps"] == n and g["oscillates"] == osc, f"{where}: steps / oscillates JS {g['steps']} {g['oscillates']}  ref {n} {osc}")
        elif kind == "func":
            q = m = "x"
            prev = None
            for t, (inp, g) in enumerate(zip(seq, res)):
                if name == "sr":
                    q = 1 if inp["s"] else 0 if inp["r"] else q
                elif name == "dlatch":
                    q = inp["d"] if inp["en"] else q
                else:
                    if prev is not None and prev["clk"] == 0 and inp["clk"] == 1:     # rising edge: d did not change with it
                        q = m
                    m = inp["d"] if inp["clk"] == 0 else m
                prev = inp
                s = g["state"]
                where = f"latchlab {name} legal after {' '.join(vec(name, i) for i in seq[:t + 1])}"
                check(s["q"] == q, f"{where}: q JS {s['q']} want {q}")
                check(q == "x" or s["qn"] == 1 - q, f"{where}: qn JS {s['qn']} want {'x' if q == 'x' else 1 - q}")
                check(g["oscillates"] is False, f"{where}: oscillates")
        else:
            where = f"latchlab sr after {' '.join(vec(name, i) for i in seq)}"
            both, rel = res[-2], res[-1]
            check(both["state"]["q"] == both["state"]["qn"] == 0 and not both["oscillates"], f"{where}: s = r = 1 should give q = qn = 0, got {both}")
            check(rel["oscillates"] is True and rel["steps"] == LATCH_CAP, f"{where}: releasing s and r together should oscillate, got {rel['oscillates']} {rel['steps']}")

    # step() alone on random states with x, and reset() / inputs()
    calls, want = [], []
    for name, gates in LATCH_NETLIST.items():
        nets = [n for n, _, _ in gates]
        calls += [["reset", [name]], ["inputs", [name]]]
        want += [js(name, {n: "x" for n in nets}), {k: 0 for k in ins[name]}]
        for _ in range(500):
            st = {n: rng.choice((0, 1, "x")) for n in nets}
            inp = {k: rng.randrange(2) for k in ins[name]}
            nxt = ref_step(gates, st, inp)
            calls.append(["step", [name, js(name, st), inp]])
            want.append({"state": js(name, nxt), "changed": nxt != st})
    for c, g, w in zip(calls, node("latchlab", calls), want):
        check(g == w, f"latchlab {c[0]}{tuple(c[1])}: JS {g}  ref {w}")


def main() -> int:
    rvdecode()
    bits()
    dptrace()
    latchlab()
    for f in failures[:20]:
        print("FAIL ", f)
    if failures:
        print(f"FAIL widgets: {len(failures)} of {checks} checks")
        return 1
    print(f"PASS widgets: {checks} checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
