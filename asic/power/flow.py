"""一次功耗测量的每一步。别的脚本都调用这里：

    netlist(设计, icg=True)            综合（tools/asic.py），返回门级网表的路径
    program("sort")                    汇编 prog/sort.s，返回 .hex 的路径
    simulate(设计, 程序, 网表)          在 tb/tb_gl.sv 里跑程序，把每根线的变化记进 VCD
    power(设计, 网表, vcd=…)           交给 OpenSTA：读网表、.lib 和 VCD，报出功耗

单位：时间 ns，电容 pF，功率 µW，能量 pJ。
模型的边界：只有单元，没有连线；没有时钟树；存储器在外面，不算。每个数旁边都要记得这几句话。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
B = HERE / "build"
sys.path[:0] = [str(HERE), str(ROOT / "tools")]
import cellsim  # noqa: E402
from env import tool_env  # noqa: E402

VDD = {"tt": 1.80, "ss": 1.60, "ff": 1.95}
IFACE = {"core_multi": ["-DONE_PORT"], "core_trap": ["-DTRAPS"]}          # 接口和别人不一样的处理器


def sh(cmd: list[str], ok: bool = True) -> str:
    p = subprocess.run([str(c) for c in cmd], cwd=HERE, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if ok and p.returncode:
        sys.exit(f"{' '.join(map(str, cmd))} 返回 {p.returncode}\n" + "\n".join(p.stdout.splitlines()[-15:]))
    return p.stdout


def fresh(out: Path, key: str) -> bool:
    """out 还是上次用同样的输入做出来的吗？摘要写在旁边的 .key 里。"""
    k = out.with_suffix(out.suffix + ".key")
    return out.exists() and k.exists() and k.read_text() == key


def digest(*parts) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p.read_bytes() if isinstance(p, Path) else str(p).encode())
        h.update(b"\0")
    return h.hexdigest()[:20]


# ───────────────────────── 综合、汇编 ─────────────────────────
def netlist(design: str, icg: bool = False, recipe: str = "area", table: Path | None = None, sets: tuple[str, ...] = ()) -> Path:
    cmd = [sys.executable, "-B", ROOT / "tools/asic.py", "synth", design, "--recipe", recipe, "--json"] + (["--icg"] if icg else []) + (["--table", table] if table else [])
    for s in sets:
        cmd += ["--set", s]
    s = json.loads(sh(cmd))
    s = s[0] if isinstance(s, list) else s
    if s.get("missing"):
        sys.exit(f"{design} 还缺文件：{' '.join(s['missing'])}")
    summary[ROOT / s["verilog"]] = s
    return ROOT / s["verilog"]


summary: dict[Path, dict] = {}          # 网表 → 综合的摘要（面积、单元数、最高频率）


def program(name: str) -> Path:
    B.mkdir(exist_ok=True)
    out = B / f"{name}.hex"
    sh([sys.executable, "-B", ROOT / "tools/rvasm.py", HERE / f"prog/{name}.s", "-o", out])
    return out


# ───────────────────────── 仿真 ─────────────────────────
def rtl(design: str) -> list[Path]:
    """设计的 RTL 文件（从 asic/designs.txt 里查）。"""
    import asic
    return [p for p in asic.designs()[design].paths("sky130")]


def simulate(design: str, prog: str, net: Path | None = None, sdf: Path | None = None, skip: int = 0, cycles: int = 2000, half: int = 10, corner: str = "tt", depth: int = 1) -> dict:
    """跑一个程序。net=None 就跑 RTL。返回 {"vcd": 路径, "cycles": 记了几个周期, "halted": 有没有停机}。"""
    tag = f"{(sdf or net).stem if net else design + '_rtl'}_{prog}"
    vcd, exe, hexf = B / f"{tag}.vcd", B / f"{tag}.vvp", program(prog)
    key = digest(HERE / "tb/tb_gl.sv", Path(cellsim.__file__), hexf, *([net] if net else rtl(design)), *([sdf] if sdf else []), skip, cycles, half)
    log = vcd.with_suffix(".out")
    if not (fresh(vcd, key) and log.exists()):
        defs = [f"-DCORE={design}", *IFACE.get(design, [])]
        if net:
            models = B / f"{net.stem}.cells.v"
            cellsim.write(net, models, corner)
            src = [models, net]
        else:
            src = [*rtl(design)]
        sh(["iverilog", "-g2012", *(["-gspecify", "-Ttyp"] if sdf else ["-gno-specify"]), "-DDEPTH=" + (str(depth) if net else "0"), *defs, "-s", "tb_gl", "-o", exe, *src, "tb/tb_gl.sv"])
        out = sh(["vvp", "-n", exe, f"+hex={hexf}", f"+vcd={vcd}", f"+skip={skip}", f"+max={cycles}", f"+half={half}", f"+regs={vcd.with_suffix('.mem')}", *([f"+sdf={sdf}"] if sdf else [])])
        log.write_text(out, encoding="utf-8")
        vcd.with_suffix(".vcd.key").write_text(key)
    out = log.read_text(encoding="utf-8")
    m = re.search(r"(停机|时间到)，共 (\d+) 个周期", out)
    if not m:
        sys.exit(f"仿真没有正常结束：\n{out[-800:]}")
    return {"vcd": vcd, "cycles": int(m[2]) - skip, "halted": m[1] == "停机", "out": out, "mem": vcd.with_suffix(".mem")}


def bench(tb: str, net: Path | None, rtl_files: list[str] = (), defs: tuple[str, ...] = (), sdf: Path | None = None) -> dict:
    """小设计：tb/tb_<tb>.sv 跑 RTL（net=None）或者门级网表。测试台自己判对错；返回 {"vcd", "out"}。"""
    B.mkdir(exist_ok=True)
    tag = f"{net.stem if net else tb + '_rtl' + ''.join(d.replace('=', '') for d in defs)}{''.join(d for d in defs if net and not d.startswith('NET')).replace('=', '')}{'_sdf' if sdf else ''}"
    vcd, exe = B / f"{tag}.vcd", B / f"{tag}.vvp"
    key = digest(HERE / f"tb/tb_{tb}.sv", Path(cellsim.__file__), *([net] if net else [HERE / r for r in rtl_files]), *([sdf] if sdf else []), *defs)
    log = vcd.with_suffix(".out")
    if not (fresh(vcd, key) and log.exists()):
        if net:
            models = B / f"{net.stem}.cells.v"
            cellsim.write(net, models)
            src, extra = [models, net], ["-DNET"]
        else:
            src, extra = [HERE / r for r in rtl_files], []
        sh(["iverilog", "-g2012", *(["-gspecify", "-Ttyp"] if sdf else ["-gno-specify"]), *extra, *(f"-D{d}" for d in defs), "-s", f"tb_{tb}", "-o", exe, *src, f"tb/tb_{tb}.sv"])
        log.write_text(sh(["vvp", "-n", exe, f"+vcd={vcd}", *([f"+sdf={sdf}"] if sdf else [])]), encoding="utf-8")
        vcd.with_suffix(".vcd.key").write_text(key)
    out = log.read_text(encoding="utf-8")
    if "PASS" not in out or "FAIL" in out:
        sys.exit(f"{tb} 的功能不对：\n{out[-600:]}")
    return {"vcd": vcd, "out": out}


# ───────────────────────── OpenSTA ─────────────────────────
SETUP = """read_liberty {lib}
read_verilog {net}
link_design {top}
create_clock -name clk -period {period} [get_ports {clk}]
set_input_delay 1 -clock clk [all_inputs -no_clocks]
set_output_delay 1 -clock clk [all_outputs]
set_driving_cell -lib_cell sky130_fd_sc_hd__inv_2 [all_inputs -no_clocks]
set_load {load} [all_outputs]
"""


def sta(net: Path, lines: list[str], top: str = "synth_top", period: float = 20, corner: str = "tt", clk: str = "clk", load: float = 0.0335, name: str = "") -> str:
    """跑一段 OpenSTA 脚本，返回它打印的东西。脚本留在 build/，可以自己再跑。"""
    text = SETUP.format(lib=os.path.relpath(cellsim.lib_path(corner), HERE), net=os.path.relpath(net, HERE), top=top, period=period, clk=clk, load=load) + "\n".join(lines) + "\nexit\n"
    f = B / f"{name or net.stem}.tcl"
    f.write_text(text, encoding="utf-8")
    out = sh(["sta", "-no_splash", "-exit", f.relative_to(HERE)])
    if re.search(r"^Error", out, re.M):
        sys.exit(f"OpenSTA 出错（{f.relative_to(HERE)}）：\n" + "\n".join(t for t in out.splitlines() if "rror" in t)[:800])
    return out


def first_json(text: str) -> dict:
    """OpenSTA 有时在 JSON 前面先印一行提示，从第一个大括号读起。"""
    return json.JSONDecoder().raw_decode(text[text.index("{"):])[0]


def delays(net: Path, top: str = "synth_top", icg: bool = False) -> Path:
    """让 OpenSTA 把每个单元的延迟写成 SDF，给仿真用。

    时钟树还没有做。门控单元有自己的延迟，后面的触发器会比别人晚收到时钟；真的芯片由时钟树把这段差补平。
    所以默认把门控单元的延迟改成 0，也就是假设时钟同时到达；icg=True 照原样留着（power.py race 用它看会出什么事）。"""
    f = B / f"{net.stem}_{'sdficg' if icg else 'sdf'}.sdf"
    sta(net, [f"write_sdf -include_typ -no_timestamp -no_version build/{f.name}"], top=top, name=f"sdf_{net.stem}")
    if not icg:
        cells = re.split(r"(?=^ *\(CELL\b)", f.read_text(encoding="utf-8"), flags=re.M)
        f.write_text("".join(re.sub(r"(?<=[(:])\d+\.\d+", "0.000", c) if "dlclkp" in c else c for c in cells), encoding="utf-8")
    return f


def power(net: Path, vcd: Path | None = None, scope: str = "tb_gl/dut", activity: float | None = None, insts: str = "", **kw) -> dict:
    """返回 {"groups": {组名: {internal, switching, leakage, total}}, "annotated": …}，单位 µW。
    vcd：用仿真得到的翻转；activity：不用仿真，假设每根输入线每个周期翻这么多次。"""
    lines = []
    if vcd:
        lines.append(f"read_vcd -scope {scope} {os.path.relpath(vcd, HERE)}")
    if activity is not None:
        lines.append(f"set_power_activity -input -activity {activity}")
    lines += ['puts "ANNOTATION"', "report_activity_annotation", 'puts "POWER"', "report_power -format json -digits 6", 'puts "CLKCAP"', "report_net -digits 6 clk", 'puts "END"']
    out = sta(net, lines, name=kw.pop("name", "") or f"power_{net.stem}", **kw)
    js = first_json(out[out.index("POWER") + 5:])
    groups = {k: {a: 1e6 * float(b) for a, b in v.items()} for k, v in js.items()}
    cap = re.search(r"Pin capacitance:\s*([\d.]+)(?:-([\d.]+))?", out)
    ann = out[out.index("ANNOTATION") + 10:out.index("POWER")]
    return {"groups": groups, "annotation": ann.strip(), "clkcap": float(cap[2] or cap[1]) if cap else None, "raw": out}
