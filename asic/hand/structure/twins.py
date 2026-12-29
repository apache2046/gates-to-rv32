"""读一份带触发器的网表，找出多余的触发器：值永远不变的，和永远跟另一个一样（或者永远相反）的。

    python3 twins.py core_trap          在处理器上找一遍，按寄存器分组列出来

分两步：
  猜    给电路随机的输入，几百份同时跑几百个周期，触发器的初值也是随机的。复位以后一次都没有分开过的，猜它们是一对
  证    假设这个周期所有的猜测都成立，下个周期还成立吗？交给 ABC。不成立就给出一组反例，用它把猜错的剔掉，再证，直到全部成立。
        再加上“复位以后的第一个周期成立”，合起来就是归纳法：从复位开始，永远成立
"""
from __future__ import annotations

import random
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import cellnet as C  # noqa: E402
import netcmp  # noqa: E402
from env import tool_env  # noqa: E402

WORK = C.ROOT / "asic/hand/build/structure/twins"
CORE = ["cpu/common/alu_pkg.sv", "cpu/common/rv_pkg.sv", "cpu/common/alu.sv", "cpu/common/regfile.sv", "cpu/common/decoder.sv", "cpu/common/lsu.sv", "cpu/trap/csr.sv", "cpu/trap/core_trap.sv", "cpu/tb/synth_top.sv"]
DEFS = "-DCORE=core_trap -DTRAPS"


class Machine:
    """展开成与门和反相器的电路，编译成一段 Python，几百份一起跑：每根线是一个大整数，一位一份。"""

    def __init__(self, n: netcmp.Netlist):
        self.n = n
        self.q = [r[1]["Q"] for r in n.regs]
        self.d = [r[1]["D"] for r in n.regs]
        short = lambda r: min(n.reg_names(r) or {"?"}, key=lambda x: (bool(re.search(r"\bret\b", x)), len(x), x))
        self.name = [re.sub(r"^(dut|u_\w+)\.", "", short(r)) for r in n.regs]
        ins = [b for w, bits in n.ports.values() if w == "input" for b in bits]
        ready, order, todo = {*ins, *self.q, "0", "1", "x"}, [], list(n.gates)
        users, need = {}, {}
        for k, (t, c) in enumerate(todo):
            src = {c["A"], c.get("B", c["A"])} - ready
            need[k] = len(src)
            for b in src:
                users.setdefault(b, []).append(k)
        stack = [k for k, x in need.items() if not x]
        while stack:
            k = stack.pop()
            order.append(k)
            for u in users.get(todo[k][1]["Y"], ()):
                need[u] -= 1
                if not need[u]:
                    stack.append(u)
        v = lambda b: {"0": "0", "1": "M", "x": "0"}.get(b, f"v[{b}]")
        text = [f"v[{todo[k][1]['Y']}] = " + (f"{v(todo[k][1]['A'])} & {v(todo[k][1]['B'])}" if todo[k][0] == "$_AND_" else f"M ^ {v(todo[k][1]['A'])}") for k in order]
        self.code = compile("\n".join(text), "circuit", "exec")
        self.get = v

    def next(self, state: list[int], ins: dict[int, int], mask: int) -> list[int]:
        v = dict(ins)
        v.update(zip(self.q, state))
        exec(self.code, {"v": v, "M": mask})                             # noqa: S102  上面自己生成的赋值语句
        return [{"0": 0, "1": mask, "x": 0}.get(b, v.get(b) if isinstance(b, int) else 0) for b in self.d]


def stimulus(ports: dict, copies: int, seed: int = 1):
    """处理器的输入：大多是合法的指令，偶尔来一次中断。别的端口全随机。"""
    r = random.Random(seed)
    ops = [0x33, 0x13, 0x13, 0x03, 0x23, 0x63, 0x6F, 0x67, 0x37, 0x17, 0x73, 0x0F]
    csrs = [0x300, 0x304, 0x305, 0x340, 0x341, 0x342, 0x343, 0x344, 0xB00, 0xB02, 0xB80, 0xB82, 0xC00, 0xC01, 0x301]
    def insn() -> int:
        if r.random() < .03:
            return r.choice((0x00100073, 0x00000073, 0x30200073, 0x10500073, r.getrandbits(32)))      # ebreak ecall mret wfi，和一条乱码
        x = r.getrandbits(32) & ~0x7F | r.choice(ops)
        if r.random() < .5:
            x &= ~0xE0000000 if r.random() < .5 else ~0xBE000000
        if x & 0x7F == 0x73:
            x = x & 0xFFFFF | r.choice(csrs) << 20
        return x
    def words(name: str, w: int, cycle: int) -> list[int]:
        if name == "imem_rdata":
            return [insn() for _ in range(copies)]
        if name.startswith("irq"):
            return [int(r.random() < .02) for _ in range(copies)]
        if name == "rst":
            return [int(cycle == 0 or r.random() < .002)] * copies
        return [r.getrandbits(w) >> r.choice((0, 0, w * 3 // 4)) for _ in range(copies)]
    def at(cycle: int) -> dict[int, int]:
        out = {}
        for name, (way, bits) in ports.items():
            if way == "input" and name != "clk":
                w = words(name, len(bits), cycle)
                for i, b in enumerate(bits):
                    out[b] = sum((x >> i & 1) << k for k, x in enumerate(w))
        return out
    return at


def guess(m: Machine, copies: int = 256, cycles: int = 300, seed: int = 1) -> list[tuple[int, int, int]]:
    """猜出来的 (谁, 和谁一样, 是不是相反)；“和谁” 是 −1 表示恒为 0（相反就是恒为 1）。"""
    mask, r = (1 << copies) - 1, random.Random(seed)
    state = [r.getrandbits(copies) for _ in m.q]                         # 上电时什么值都有可能
    sign, sig, moved = None, [0] * len(m.q), [False] * len(m.q)
    at = stimulus(m.n.ports, copies, seed)
    for c in range(cycles):
        state = m.next(state, at(c) | {b: 0 for b in m.n.ports["clk"][1]}, mask)
        if sign is None:
            sign = [s & 1 for s in state]                                # 正好相反的也要认出来：按复位后第 0 份的值统一方向
        for i, s in enumerate(state):
            t = s ^ (mask if sign[i] else 0)
            moved[i] |= t != 0
            sig[i] = hash((sig[i], t))
    first, out = {}, []
    for i in range(len(m.q)):
        if not moved[i]:
            out.append((i, -1, sign[i]))
        elif (k := (sig[i],)) in first:
            j = first[k]
            out.append((i, j, sign[i] ^ sign[j]))
        else:
            first[k] = i
    return out


def prove(m: Machine, pairs: list[tuple[int, int, int]], say=print) -> list[tuple[int, int, int]]:
    """归纳：把猜一样的合成一个当前值，看它们的下一个值是不是还一样。"""
    WORK.mkdir(parents=True, exist_ok=True)
    ins = [b for name, (w, bits) in m.n.ports.items() if w == "input" for b in bits]
    wire = lambda b: {"0": "zero", "1": "one", "x": "zero"}.get(b, f"n{b}")
    for turn in range(200):
        if not pairs:
            return []
        gone = {i: (j, s) for i, j, s in pairs}
        body = [".names one\n1", ".names zero"]
        for i, q in enumerate(m.q):
            j, s = gone.get(i, (i, 0))
            src = "zero" if j < 0 else f"q{j}"
            body.append(f".names {src} n{q}\n{0 if s else 1} 1")
        for t, k in m.n.gates:
            body.append(f".names {wire(k['A'])} {wire(k['B'])} {wire(k['Y'])}\n11 1" if t == "$_AND_" else f".names {wire(k['A'])} {wire(k['Y'])}\n0 1")
        for part in ("step", "base"):
            # base：复位的那个周期，触发器原来是什么值都行，不许用上面的假设
            text = list(body)
            if part == "base":
                text[2:2 + len(m.q)] = [f".names q{i} n{q}\n1 1" for i, q in enumerate(m.q)]
                text.append(f".names n{m.n.ports['rst'][1][0]}\n1")
            free = [f"n{b}" for b in ins if not (part == "base" and b == m.n.ports["rst"][1][0])]
            head = ".model t\n.inputs " + " ".join(free + [f"q{i}" for i in range(len(m.q))]) + "\n.outputs " + " ".join(f"o{k}" for k in range(len(pairs))) + "\n"
            for side in "ab":
                outs = []
                for k, (i, j, s) in enumerate(pairs):
                    src, inv = (wire(m.d[i]), 0) if side == "a" else ("zero" if j < 0 else wire(m.d[j]), s)
                    outs.append(f".names {src} o{k}\n{0 if inv else 1} 1")
                (WORK / f"{part}_{side}.blif").write_text(head + "\n".join(text + outs) + "\n.end\n", encoding="utf-8")
            r = subprocess.run(["yosys-abc", "-c", f"cec -T 600 {part}_a.blif {part}_b.blif"], cwd=WORK, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
            out = r.stdout + r.stderr
            if "Networks are equivalent" in out:
                continue
            pat = re.search(r"^INPUT: (.*)$", out, re.M)
            if not pat:
                raise RuntimeError("ABC 没有给出结论：" + out[-400:])
            val = {a: int(b) for a, b in re.findall(r"(\w+) = 1'h([01])", pat[1])}
            state = [val.get(f"q{i}", 0) for i in range(len(m.q))]
            if part == "step":
                for i, (j, s) in gone.items():
                    state[i] = (0 if j < 0 else state[j]) ^ s
            inp = {b: val.get(f"n{b}", 0) for b in ins}
            if part == "base":
                inp[m.n.ports["rst"][1][0]] = 1
            nxt = m.next(state, inp, 1)
            bad = [(i, j, s) for i, j, s in pairs if nxt[i] != ((0 if j < 0 else nxt[j]) ^ s)]
            if not bad:
                raise RuntimeError("反例在自己的仿真里重现不出来")
            pairs = [p for p in pairs if p not in bad]
            say(f"  第 {turn + 1} 次（{'下个周期' if part == 'step' else '复位以后'}）：反例剔掉 {len(bad)} 个，还剩 {len(pairs)} 个")
            break
        else:
            return pairs
    raise RuntimeError("没有收敛")


def groups(m: Machine, pairs) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for i, j, s in pairs:
        what = f"恒为 {s}" if j < 0 else ("等于 " if not s else "正好和它相反：") + re.sub(r"\[\d+\]$", "", m.name[j])
        out.setdefault(re.sub(r"\[\d+\]$", "", m.name[i]) + "|" + what, []).append(m.name[i] + ("" if j < 0 else " ← " + m.name[j]))
    return out


def main() -> int:
    if sys.argv[1:] != ["core_trap"]:
        sys.exit(__doc__)
    WORK.mkdir(parents=True, exist_ok=True)
    n = netcmp.prepare(C.ROOT, " ".join(CORE), WORK / "core.json", None, "synth_top", DEFS)
    m = Machine(n)
    print(f"{len(m.q)} 只触发器，{len(n.gates)} 个与门和反相器")
    p = guess(m)
    print(f"仿真以后猜有 {len(p)} 只是多余的")
    p = prove(m, p)
    print(f"证明了 {len(p)} 只：")
    for k, v in sorted(groups(m, p).items(), key=lambda x: -len(x[1])):
        a, b = k.split("|")
        print(f"  {len(v):>4}  {a:<22}{b:<34}例如 {v[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
