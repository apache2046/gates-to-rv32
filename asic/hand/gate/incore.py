"""把手工的零件装回处理器：跑处理器自己的测试，再把整颗处理器综合一遍，看换了零件以后多大、多快。

    python3 incore.py test  nets/alu_2000.v            官方指令测试 + 随机程序，在 RTL 处理器里用这份网表当 ALU
    python3 incore.py broken nets/alu_2000.v           先把两个门的输入对调，看测试会不会发现
    python3 incore.py synth                            整颗 core_trap 综合很多次：课程的 ALU、手工的结构写成式子、手工的网表，各取最好的

网表装进 RTL 处理器仿真时，每种单元配一个从 .lib 抄来的功能模型，不带延迟；延迟归时序分析管。
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import rival  # noqa: E402
import torl  # noqa: E402
from env import tool_env  # noqa: E402

ROOT, BUILD = C.ROOT, HERE / "build" / "incore"
CORE = ["cpu/common/alu_pkg.sv", "cpu/common/rv_pkg.sv", "ALU", "cpu/common/regfile.sv", "cpu/common/decoder.sv", "cpu/common/lsu.sv", "cpu/trap/csr.sv", "cpu/trap/core_trap.sv", "cpu/tb/synth_top.sv"]


def models(m: dict) -> str:
    """网表里用到的每种单元的功能模型。"""
    out = []
    for t in sorted({c["type"] for c in m["cells"].values()}):
        c = C.INFO[t]
        ins, outs = C.INS[c["short"]], [p for p in c["pins"] if p["direction"] == "output"]
        body = "\n".join(f"    assign {p['name']} = " + p["function"].replace("!", "~") + ";" for p in outs)
        body = re.sub(r"= 1;", "= 1'b1;", re.sub(r"= 0;", "= 1'b0;", body))
        out.append(f"module {t} (" + ", ".join([f"input {q}" for q in ins] + [f"output {p['name']}" for p in outs]) + f");\n{body}\nendmodule\n")
    return "\n".join(out)


def as_rtl(net: Path, with_models: bool, equations: bool = False) -> Path:
    """网表外面包一层和 cpu/common/alu.sv 一样的壳。文件名开头是 alu，处理器的 Makefile 就知道它顶替谁。

    equations：不要单元，把每个门写成一行式子，让工具自己挑（见 torl.py）。
    """
    m = C.read(net, "alu")
    BUILD.mkdir(parents=True, exist_ok=True)
    f = BUILD / f"alu__{net.stem}{'_eq' if equations else '' if with_models else '_cells'}.sv"
    text = torl.rtl(m, "alu_netlist") if equations else re.sub(r"\bmodule alu\b", "module alu_netlist", net.read_text(encoding="utf-8"))
    shell = ("module alu (\n    input  logic [31:0] a, b,\n    input  alu_pkg::alu_op_t op,\n    output logic [31:0] y\n);\n"
             "    alu_netlist u_net (.a(a), .b(b), .op(op), .y(y));\nendmodule\n")
    f.write_text(f"// 由 incore.py 从 {net.name} 写出\n/* verilator lint_off DECLFILENAME */\n/* verilator lint_off UNUSEDSIGNAL */\n{shell}\n{text}\n" + (models(m) if with_models else ""), encoding="utf-8")
    return f


def make(*args, limit: int = 1800) -> str:
    r = subprocess.run(["make", "-s", "-C", str(ROOT / "cpu/trap"), f"B={BUILD / 'sim'}", *args], env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=limit)
    text = r.stdout + r.stderr
    if r.returncode:
        raise SystemExit(text[-1500:] + f"\nFAIL  make {' '.join(args)}")
    return text


def test(net: Path) -> None:
    run_tests(as_rtl(net, True))


def run_tests(f: Path) -> None:
    """f：顶替 cpu/common/alu.sv 的文件，名字以 alu 开头。"""
    for args in (["rvtests"], ["vsim-random", "N=40", "LEN=2000"]):
        text = make(*args, f"DUT={f}")
        print("\n".join(x for x in text.split("\n") if re.search(r"PASS|FAIL|通过", x)))


def broken(net: Path) -> None:
    """对调两个同样的门的第一只输入脚：功能错了，网表看上去完全正常。"""
    m = C.read(net, "alu")
    kind = max(C.count(m).items(), key=lambda x: x[1] if x[0].startswith(("nand2", "nand3")) else 0)[0]
    same = [i for i, c in m["cells"].items() if C.INFO[c["type"]]["short"] == kind]
    a, b = (m["cells"][same[k]]["connections"] for k in (len(same) // 4, len(same) // 2))
    pin = C.INS[kind][0]
    a[pin], b[pin] = b[pin], a[pin]
    f = BUILD / "wrong.v"
    BUILD.mkdir(parents=True, exist_ok=True)
    C.write(m, f)
    print(f"对调了两个 {kind} 的 {pin} 脚")
    test(f)


def core(alu, recipe: str, target: int, front: str = "", apart: tuple = ()) -> dict:
    alu = [alu] if isinstance(alu, str) else list(alu)
    src = [x for f in CORE for x in (alu if f == "ALU" else [f])]
    return rival.synth("core_" + Path(alu[-1]).stem, src, "synth_top", front, recipe, target, defs="-DCORE=core_trap -DTRAPS", apart=apart)


def _core(a) -> tuple:
    os.nice(10)
    who, alu, recipe, target, front, apart = a
    m = core(alu, recipe, target, front, apart)
    return who, f"{recipe} {front} {target}".replace("  ", " "), C.area(m), J.timing(m)


def synth() -> None:
    """每一方都综合同样多次：同样的配方、同样的目标延迟，再各乘三种变化。

    课程的 RTL 换三种加法器结构；手工的换三份大小不同的 ALU，另一方把这三份的结构写成式子；alu_lean.sv 换三种进位树，压平了做，或者三块分开做。
    """
    import bench
    aims = [(r, t) for r in ("area", "speed", "A0", "A2", "A3", "D1", "D4", "K5", "K5x", "C5", "K3") for t in ((1000, 2500, 4000, 100_000) if r not in rival.NO_TARGET else (1000,))]
    nets = [HERE / "nets" / f"alu_core_hand_{t}.v" for t in (1400, 1600, 2500)]
    here = lambda f: os.path.relpath(f, ROOT)                                # noqa: E731
    lean = []
    for tree in (0, 1, 2):
        f = BUILD / f"alu_lean{tree}.sv"
        f.write_text((HERE / "rtl/alu_lean.sv").read_text(encoding="utf-8").replace("module alu #(\n    parameter int TREE = 0", f"module alu #(\n    parameter int TREE = {tree}"), encoding="utf-8")
        lean.append(("asic/hand/gate/rtl/alu_ctl.sv", here(f)))
    sides = {"工具，课程的 ALU": [("cpu/common/alu.sv", f, ()) for f in ("", "ks", "sklansky")],
             "工具，同样的结构": [(here(as_rtl(n, False, True)), "", ()) for n in nets],
             "工具，alu_lean.sv": [(x, "", ()) for x in lean],
             "同上，三块分开": [(x, "", ("alu_ctl", "lean_shift", "*lean_arith*")) for x in lean],
             "换上手工的 ALU": [(here(as_rtl(n, False)), "", ()) for n in nets]}
    rows = list(bench.work(_core, [(who, alu, r, t, f, apart) for who, v in sides.items() for r, t in aims for alu, f, apart in v]))
    print("整颗 core_trap，不算连线。每一方综合的次数：" + "，".join(f"{w} {sum(r[0] == w for r in rows)}" for w in sides))
    at = (3200, 3400, 3700, 4000, 5000, 6000, 8000)
    print(f"{'周期不超过 ps':<14}" + "".join(f"{x:>9}" for x in at))
    best = {}
    for who in sides:
        best[who] = [min((r[2] for r in rows if r[0] == who and r[3] <= x), default=None) for x in at]
        print(f"{who:<{20 - sum(ord(c) > 255 for c in who)}}" + "".join(f"{v:>9,.0f}" if v else f"{'—':>9}" for v in best[who]) + f"   最快 {min(r[3] for r in rows if r[0] == who):.0f} ps")
    first, *others, hand = best.values()
    least = [min((v[i] for v in (first, *others) if v[i]), default=None) for i in range(len(at))]
    for name, low in (("手工比课程的", first), ("手工比最好的工具", least)):
        print(f"{name:<{20 - len(name)}}" + "".join(f"{100 * (h / w - 1):>8.1f}%" if h and w else f"{'—':>9}" for w, h in zip(low, hand)))


if __name__ == "__main__":
    if sys.argv[1:] == ["synth"]:
        synth()
    elif len(sys.argv) == 3 and sys.argv[1] in ("test", "broken"):
        {"test": test, "broken": broken}[sys.argv[1]](Path(sys.argv[2]).resolve())
    else:
        sys.exit(__doc__)
