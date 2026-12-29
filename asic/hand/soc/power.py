"""布好线的核耗多少电。两种算法：
    默认的翻转率     每根线都按同一个比例翻转，工具自己往后推。只能粗看，门控时钟、只有一个字在写的寄存器堆，它都估不准
    真的程序         门级仿真跑一个程序，把每根线实际翻了几次记下来（VCD），再乘上提取出来的电容

    python3 power.py 目录 …                 目录是 build/flow/ 下的一次运行，或者 published（asic/gds 的成品）
    python3 power.py 目录 … --prog sort     换一个程序（asic/power/prog/ 里的，默认 sort）
    python3 power.py 目录 … --sdf           仿真时带上单元和连线的延迟，毛刺也数进去

统一用课程自己编译的 OpenSTA 3.2.0。LibreLane 里带的是 3.1.0，它把翻转率穿过异或门的方法不同，两个版本的数不能放在一起比；
加 --old 可以看它给多少。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "asic/hand/lib"), str(ROOT / "asic/power")]
import cellsim  # noqa: E402
import flow as F  # noqa: E402
import gate  # noqa: E402
import judge as J  # noqa: E402

B = HERE / "build" / "power"
GDS = ROOT / "asic/gds"


def case_of(name: str) -> tuple[Path, dict[str, Path], dict]:
    """（网表，三套寄生参数，约束要用的 case）"""
    if name.startswith("published") or name.startswith("flow_"):                       # LibreLane 从头跑到尾的：asic/gds 的成品，或者 tool.py full 做的
        d = GDS / "build/rv32/run/final" if name.startswith("published") else HERE / "build/core" / name[5:] / "final"
        return d / "nl/rv32_top.nl.v", {w: next((d / "spef" / w).glob("*.spef")) for w in ("nom", "min", "max")}, {"name": name}
    d = F.OUT / name
    return d / "out.v", {w: d / f"{w}.spef" for w in ("nom", "min", "max")}, json.loads((d / "case.json").read_text(encoding="utf-8"))


def sta(d: Path, net: Path, spef: Path, case: dict, corner: str, more: list[str], old: bool = False) -> str:
    # 各方自己加的时序约束（case["sdc"]）这里一律不要。手工的核为了查写脉冲，把译码器到脉冲的那条路关掉了；
    # 算功耗的时候，翻转也是顺着这些路传的，传不到，工具就当它是时钟：31 根写脉冲按每个周期都在动来算，多出将近一半
    (d / "core.sdc").write_text(F.sdc({**case, "sdc": ""}), encoding="utf-8")
    t = [f"read_liberty {F.lib(corner)}", f"read_verilog {net}", "link_design rv32_top", "source core.sdc", "set_propagated_clock [all_clocks]", f"read_spef {spef}", *more, "exit"]
    f = d / f"sta_{'old' if old else 'new'}.tcl"
    f.write_text("\n".join(t) + "\n", encoding="utf-8")
    exe = J.VENV_STA if old or not J.STA.exists() else J.STA
    p = subprocess.run([str(exe), "-exit", "-no_splash", f.name], cwd=d, env=F.native_env(2), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    return p.stdout + p.stderr


def table(text: str) -> dict:
    """report_power 的表，mW。"""
    out = {}
    for k, a, b, c, t in re.findall(r"^(Sequential|Combinational|Clock|Macro|Pad|Total)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", text.split("=== power")[-1], re.M):
        try:
            out[k.lower()] = 1000 * float(t)
        except ValueError:
            pass
    if "total" not in out:
        raise RuntimeError(text[-500:])
    return out


def program(name: str) -> Path:
    src = ROOT / f"asic/power/prog/{name}.s"
    f = B / f"{name}.hex"
    B.mkdir(parents=True, exist_ok=True)
    if not f.exists():
        gate.sh([sys.executable, "-B", ROOT / "tools/rvasm.py", src, "-o", f], B)
    return f


def from_zero(text: str, ns: int = 1) -> str:
    """两个咬住的门存一位，上电时是 0 还是 1 谁也说不准，仿真里就是 x；没有写过的寄存器一读，x 满处跑，每一次都被算成翻转。
    触发器的模型从 0 开始，这里也让存储门从 0 开始：头 ns 纳秒按住，然后放开。带延迟仿真的时候，写脉冲也要过一会儿才稳，
    放得太早它们又变成 x；所以按 45 ns，那时候还在复位里。"""
    y = [re.search(r"\.Y\s*\((.*?)\s*\)", m[1], re.S)[1] for m in re.finditer(r"a21oi_1 \\?\S*rf\.q_w\d+_b\d+ \s*\((.*?)\);", text, re.S)]
    if not y:
        return text
    k = text.rindex("endmodule")
    one = lambda w: w + " " if w.startswith("\\") else w
    return text[:k] + "initial begin\n" + "".join(f"  force {one(w)} = 1'b0;\n" for w in y) + f"  #{ns};\n" + "".join(f"  release {one(w)};\n" for w in y) + "end\n" + text[k:]


def simulate(d: Path, net: Path, prog: str, sdf: Path | None = None) -> tuple[Path, int]:
    text = re.sub(r"^\s*sky130_fd_sc_hd__(?:fill|tap|decap|diode)\w* .*?;\n", "", net.read_text(encoding="utf-8"), flags=re.M | re.S)       # 只占地方、没有功能的单元
    net = d / "sim.v"
    net.write_text(text, encoding="utf-8")
    cellsim.write(net, d / "cells.v")
    net.write_text(from_zero(text, 45 if sdf else 1), encoding="utf-8")
    vcd = d / f"{prog}{'_sdf' if sdf else ''}.vcd"
    gate.iverilog(["-g2012", *(["-gspecify", "-Ttyp", f'-DSDF_FILE="{sdf}"'] if sdf else ["-gno-specify"]), "-DHALF=10", "-DMEM_NS=4", "-s", "tb", "cells.v", net, GDS / "designs/rv32/tb.sv"], d)
    log = gate.sh(["vvp", "-n", "tb.vvp", f"+prog={program(prog)}", f"+vcd={vcd}", "+all", "+max=20000"], d)
    m = re.search(r"停机：(\d+) 拍", log)
    if not m or "PASS" not in log:
        raise RuntimeError("门级仿真没有跑完：" + log[-400:])
    return vcd, int(m[1])


def unknown(vcd: Path, after: float = 200.0) -> int:
    """after ns 以后还有几次变成 x 或 z。OpenSTA 把 0 → x → 0 记成两次翻转，有它们功耗就算多了。"""
    now, n, unit = 0.0, 0, 1e-3
    with open(vcd, encoding="utf-8", errors="replace") as f:
        for s in f:
            c = s[0]
            if c == "#":
                now = int(s[1:]) * unit
            elif now > after and (c in "xzXZ" or (c == "b" and ("x" in s.split()[0] or "z" in s.split()[0]))):
                n += 1
            elif "$timescale" in s:
                unit = {"1ps": 1e-3, "1ns": 1.0, "10ps": 1e-2, "100ps": 0.1}[re.sub(r"\$timescale|\$end|\s", "", s if "$end" in s else s + next(f)) or "1ps"]
    return n


def counted(vcd: Path) -> tuple[dict[str, tuple[int, float]], float]:
    """每根线在仿真里翻了几次、有几成时间是 1；还有仿真一共多少 ns。复位那几拍也算在里面，和 OpenSTA 读 VCD 时一样。"""
    ids: dict[str, list] = {}
    state: dict[str, list] = {}                                # 代号 → [现在的值, 翻了几次, 上次变的时刻, 高了多久]
    now, scope, unit = 0, [], 1e-3
    with open(vcd, encoding="utf-8", errors="replace") as f:
        for s in f:
            c = s[0]
            if c == "#":
                now = int(s[1:])
            elif c in "01xz":
                k, q = s[1:].strip(), state.get(s[1:].strip())
                if q is None:
                    state[k] = [c, 0, now, 0]
                elif q[0] != c:
                    q[3] += (now - q[2]) if q[0] == "1" else 0
                    q[0], q[1], q[2] = c, q[1] + 1, now
            elif s.startswith("$scope"):
                scope.append(s.split()[2])
            elif s.startswith("$upscope"):
                scope.pop()
            elif s.startswith("$var") and scope == ["tb", "dut"]:
                q = s.split()
                ids.setdefault(q[3], []).append("".join(q[4:-1]).replace("\\", ""))
            elif s.startswith("$timescale"):
                unit = {"1ps": 1e-3, "10ps": 1e-2, "100ps": 0.1, "1ns": 1.0}[re.sub(r"\$timescale|\$end|\s", "", s if "$end" in s else s + next(f)) or "1ps"]
    out = {}
    for k, names in ids.items():
        q = state.get(k)
        if q:
            out |= {n: (q[1], (q[3] + (now - q[2] if q[0] == "1" else 0)) / max(now, 1)) for n in names}
    return out, now * unit


def not_clocks(text: str, vcd: Path, period: float) -> list[str]:
    """工具当成时钟来算的脚，仿真里数出来却不是每个周期翻两次的。应当一只也没有；有，功耗就算错了。"""
    toggles, ns = counted(vcd)
    out, pins = [], re.findall(r"^K (\S+) (\S+)$", text, re.M)
    if not pins:
        raise RuntimeError("一只时钟脚也没有报出来，分析多半没有跑完：" + text[-400:])
    for pin, net in pins:
        q = toggles.get(net.replace("\\", ""))
        if q and abs(q[0] / ns - 2 / period) > 0.02 / period:
            out.append(f"{pin}：数出来 {q[0]} 次，应当是 {2 * ns / period:.0f} 次")
    return out


CLOCKS = ('foreach c [get_cells *] { foreach p [get_pins -of_objects $c] { if {[get_property $p direction] eq "output" && [lindex [get_property $p activity] 2] eq "clock"} '
          '{ set n [get_nets -of_objects $p]; if {$n ne "" && $n ne "NULL"} { puts "K [get_full_name $p] [get_full_name $n]" } } } }')         # 时钟树里有只当负载用的单元，输出什么也不接


def measure(name: str, prog: str = "sort", sdf: bool = False, old: bool = False, corner: str = "tt") -> dict:
    net, spef, case = case_of(name)
    d = B / name
    d.mkdir(parents=True, exist_ok=True)
    r = {"name": name, "default": table(sta(d, net, spef["nom"], case, corner, ['puts "=== power"', "report_power -digits 6"], old))}
    f = None
    if sdf:
        f = d / "nom.sdf"
        sta(d, net, spef["nom"], case, corner, [f"write_sdf -include_typ -no_timestamp -no_version {f.name}"])
    vcd, cycles = simulate(d, net, prog, f)
    bad = unknown(vcd)
    if bad:
        raise RuntimeError(f"复位以后还有 {bad:,} 次变成 x 或 z，功耗会算多")
    text = sta(d, net, spef["nom"], case, corner, [f"read_vcd -scope tb/dut {vcd}", CLOCKS, 'puts "=== ann"', "report_activity_annotation", 'puts "=== power"', "report_power -digits 6"], old)
    wrong = not_clocks(text, vcd, case.get("period", 20.0))
    if wrong:
        raise RuntimeError(f"{len(wrong)} 只脚被当成了时钟，其实不是：" + "；".join(wrong[:3]))
    ann = re.findall(r"^(\w+)\s+(\d+)", text.split("=== ann")[1].split("=== power")[0], re.M)
    r |= {"program": prog, "cycles": cycles, "real": table(text), "annotated": dict(ann)}
    vcd.unlink()
    return r


def main(a: list[str]) -> int:
    if not a:
        print(__doc__)
        return 0
    prog = a[a.index("--prog") + 1] if "--prog" in a else "sort"
    names = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] != "--prog")]
    print(f"{'':<22}{'默认翻转率 mW':>10}{'程序 ' + prog + ' mW':>12}{'时钟':>7}{'触发器':>6}{'逻辑':>7}")
    for n in names:
        r = measure(n, prog, "--sdf" in a, "--old" in a)
        q = r["real"]
        print(f"{n:<24}{r['default']['total']:>14.3f}{q['total']:>16.3f}{q.get('clock', 0):>9.3f}{q.get('sequential', 0):>9.3f}{q.get('combinational', 0):>9.3f}   {r['cycles']} 拍，标上翻转的脚 {r['annotated']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
