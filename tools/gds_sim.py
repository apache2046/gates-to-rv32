"""门级仿真：把流程最后交出来的网表放回原来的测试台里跑。只用标准库；仿真器是 Icarus Verilog。

    python3 tools/gds_sim.py counter rtl                      原来的 RTL，作对照
    python3 tools/gds_sim.py counter gate                     最后的网表 + 工艺库的单元模型，只看逻辑功能
    python3 tools/gds_sim.py counter sdf                      再加上从版图提取的延迟（SDF），默认用最慢的 corner
    python3 tools/gds_sim.py counter all                      上面三种一个接一个
    python3 tools/gds_sim.py counter sdf --corner min_ff_n40C_1v95 --half 5 --vcd wave.vcd

    --tag 名字      用哪一次流程的结果，默认 run
    --half 纳秒     半个时钟周期，默认取流程配置里周期的一半
    --prog 文件     rv32：要跑的程序（.hex），默认是设计目录里的 prog.hex

测试台都是设计目录里的 tb.sv，三种跑法用的是同一份。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import LOCAL, ROOT  # noqa: E402
from gds import sram_missing, NO_SRAM, BUILD, GDS  # noqa: E402
from setup_gds import PDK, PDK_ROOT  # noqa: E402

CELLS = PDK_ROOT / PDK / "libs.ref" / "sky130_fd_sc_hd" / "verilog"
BIN = LOCAL / "oss-cad-suite" / "bin"
WORST = "max_ss_100C_1v60"


def sources(design: str) -> tuple[list[Path], str]:
    """设计的 RTL 文件和顶层名，直接从流程的配置里取，免得写两遍。"""
    d = GDS / "designs" / design
    text = (d / "config.yaml").read_text(encoding="utf-8")
    top = re.search(r"^DESIGN_NAME:\s*(\S+)", text, re.M)[1]
    block = re.search(r"^VERILOG_FILES:(.*\n(?:[ \t]*(?:-|#).*\n)*)", text, re.M)[1]          # 写成一行 [a, b]，或者一行一个 - a
    files = [d / m for m in re.findall(r"^[^#\n]*?dir::([^\s,\]]+)", block, re.M)] if "[" not in block else [d / m for m in re.findall(r"dir::([^\s,\]]+)", block)]
    return files, top


KNOWN = [   # 工具的提示里，哪些是意料之中的，各是什么意思
    (r"\$setuphold timestamp/timecheck conditions are not currently supported", "这一版 Icarus 不查 setup 和 hold，跳过了；延迟照算"),
    (r"Unable to match (HOLD|SETUP)", "同上：SDF 里的 setup 和 hold 没有用上。时序对不对，以时序报告为准"),
    (r"window in \S+ contains no simulation tick", "单元模型里的 setup 和 hold 写的都是 0，等 SDF 读进来才有真的数"),
    (r"negative HOLD must be zero", "负的 hold 当成 0 处理（检查变严，不会漏）"),
    (r"both SETUPHOLD limits in \S+ are zero", "SDF 先给 hold、后给 setup，读到前一半时两个都是 0"),
    (r"Could not (find|insert) intermodpath|port1 = (LO|HI),|port2 = \S+, port2_has_index", "接常数 0 或 1 的输出没有连线延迟可加；常数不会变，没有影响"),
    (r"Chosen value not defined", "SDF 开头的电压、温度没有写典型值，与延迟无关"),
]


def summary(lines: list[str]) -> list[str]:
    """同一种提示只留一行，后面写上有几条；不认识的原样留下。"""
    count: dict[str, int] = {}
    out = []
    for x in lines:
        if "sorry: constant selects in always_" in x:    # 无害：多算几次，结果不变（labs/common.mk 也滤掉这一句）
            continue
        for pat, mean in KNOWN:
            if re.search(pat, x):
                count[mean] = count.get(mean, 0) + 1
                break
        else:
            out.append(x)
    return [f"（提示 {n} 条：{m}）" for m, n in count.items()] + out


def split_sdf(src: Path, dst: Path, macros: list[str]) -> float:
    """把宏的那几块从 SDF 里拿掉，其余原样写到 dst。返回宏的读延迟里最大的一个，单位 ns。

    宏的引脚是总线，SDF 写成 dout0[0]，Icarus 读到这里就停，后面的单元一个也得不到延迟。"""
    slowest, out = 0.0, []
    for block in re.split(r"(?m)^(?= \(CELL$)", src.read_text(encoding="utf-8")):
        if any(f'(CELLTYPE "{m}")' in block for m in macros):
            slowest = max([slowest, *(float(x) for x in re.findall(r"\(IOPATH \S+ \S+ \([\d.]+:([\d.]+):", block))])
            tail = re.search(r"(?m)^\)\s*\Z", block)             # 恰好是最后一块时，文件的右括号要留下
            block = tail[0] if tail else ""
        out.append(block)
    dst.write_text("".join(out), encoding="utf-8")
    return slowest


def sram_model(src: Path, dst: Path, delay: float = 0.0) -> Path:
    """工艺库里的 SRAM 模型先用了数组 mem、后面才声明，Icarus 不收。在 build/ 里写一份，把声明挪到前面，再补上时间单位。

    模型自己的读延迟是随手写的 3 ns。delay 不是 0 时换成它。"""
    t = src.read_text(encoding="utf-8")
    decl = re.search(r"^\s*reg \[DATA_WIDTH-1:0\]\s+mem \[0:RAM_DEPTH-1\];\n", t, re.M)
    first = re.search(r"^\s*reg\s+csb0_reg;\n", t, re.M)
    if decl and first and first.start() < decl.start():
        t = t[:first.start()] + decl[0] + t[first.start():decl.start()] + t[decl.end():]
    if delay:
        t, n = re.subn(r"parameter DELAY = 3 ;", f"parameter DELAY = {delay:g} ;", t)
        if n != 1:
            sys.exit(f"{src.name} 里没有找到读延迟的参数")
    dst.write_text("`timescale 1ns/1ps\n" + t, encoding="utf-8")
    return dst


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    design, mode = argv[0], argv[1]
    opt = {"tag": "run", "corner": WORST, "half": "", "vcd": "", "prog": ""}
    rest, i = [], 2
    while i < len(argv):
        k = argv[i].lstrip("-")
        if argv[i].startswith("--") and k in opt:
            opt[k] = argv[i + 1]
            i += 2
        else:
            rest.append(argv[i])                     # 其余原样交给仿真（+plusargs）或编译（-D…）
            i += 1
    if sram_missing(design):
        print(NO_SRAM)
        return 0
    if mode == "all":                                # 三种跑法一个接一个，哪一种不对就停
        return next((rc for m in ("rtl", "gate", "sdf") for rc in [main([design, m, *argv[2:]])] if rc), 0)
    files, top = sources(design)
    macros = [m for m in sorted((PDK_ROOT / PDK / "libs.ref" / "sky130_sram_macros" / "verilog").glob("*.v"))      # 用到的 SRAM 宏的行为模型
              if any(m.stem in f.read_text(encoding="utf-8") for f in files)]
    tb = GDS / "designs" / design / "tb.sv"
    run = BUILD / design / opt["tag"]
    out = BUILD / design / "sim"
    out.mkdir(parents=True, exist_ok=True)
    exe = out / f"{opt['tag']}_{mode}.vvp"
    cmd = [str(BIN / "iverilog"), "-g2012", "-o", str(exe), "-s", "tb"]
    if mode != "rtl":
        if not (run / "final" / "nl" / f"{top}.nl.v").exists():
            sys.exit(f"没有 {(run / 'final').relative_to(ROOT)}；先运行 python3 tools/gds.py run {design} --tag {opt['tag']}")
        files = [CELLS / "primitives.v", CELLS / "sky130_fd_sc_hd.v", run / "final" / "nl" / f"{top}.nl.v"]
        cmd += ["-DGATE"]
    delay = 0.0
    if mode == "gate":                               # FUNCTIONAL：单元模型只有逻辑；触发器固定延迟 UNIT_DELAY
        cmd += ["-DFUNCTIONAL", "-DUNIT_DELAY=#0.1"]
    elif mode == "sdf":
        sdf = run / "final" / "sdf" / opt["corner"] / f"{top}__{opt['corner']}.sdf"
        if macros:
            delay = split_sdf(sdf, out / sdf.name, [m.stem for m in macros])
            sdf = out / sdf.name
        cmd += ["-DUNIT_DELAY=", "-gspecify", "-ginterconnect", "-Ttyp", f'-DSDF_FILE="{sdf}"']
    if (run / "resolved.json").exists():
        period = json.loads((run / "resolved.json").read_text())["CLOCK_PERIOD"]
    else:                                                    # 流程还没跑过：看设计自己的配置
        period = re.search(r"^CLOCK_PERIOD:\s*([\d.]+)", (GDS / "designs" / design / "config.yaml").read_text(encoding="utf-8"), re.M)[1]
    half = opt["half"] or f"{float(period) / 2:g}"
    cmd += [f"-DHALF={half}", *[a for a in rest if not a.startswith("+")], *map(str, files + [sram_model(m, out / m.name, delay) for m in macros]), str(tb)]
    note = {"rtl": "RTL", "gate": "门级网表，单元只有逻辑功能", "sdf": f"门级网表 + 版图延迟（{opt['corner']}）"}[mode]
    print(f"{note}，时钟周期 {2 * float(half):g} ns", flush=True)
    if delay:
        print(f"  存储器的读延迟照时序库：下降沿之后 {delay:.2f} ns")
    r = subprocess.run(cmd, capture_output=True, text=True)
    for x in summary([x for x in (r.stdout + r.stderr).splitlines() if x.strip()])[:12]:
        print("  iverilog：" + x.replace(str(ROOT) + "/", "")[:170])
    if r.returncode:
        return r.returncode
    args = [a for a in rest if a.startswith("+")]
    if opt["vcd"]:
        args.append(f"+vcd={Path(opt['vcd']).resolve()}")
    prog = Path(opt["prog"]) if opt["prog"] else next((d / "prog.hex" for d in (tb.parent, GDS / "designs" / "rv32") if (d / "prog.hex").exists()))
    if prog.exists():
        args.append(f"+prog={prog.resolve()}")
    t0 = time.time()
    r = subprocess.run([str(BIN / "vvp"), "-n", str(exe), *args], capture_output=True, text=True)
    lines = [x for x in (r.stdout + r.stderr).splitlines() if x.strip()]
    keep = summary([x for x in lines if not re.match(r"VCD info|.*\$finish called", x)])
    late = [x for x in keep if x.startswith("Timing violation")]
    keep = [x for x in keep if not x.startswith("Timing violation")]
    for x in late[:3]:
        m = re.search(r"\$\w+ (\w+) at ([\d.]+).*interval=([\d.]+) limit=([\d.]+).*scope=(\S+)", x)
        print(f"  时序违例：{m[5]} 在 {m[2]} ns，{m[1]} 只有 {m[3]} ns，要 {m[4]} ns" if m else "  " + x)
    if len(late) > 3:
        print(f"  （时序违例一共 {len(late)} 条）")
    for x in keep[:40]:
        print("  " + x.replace(str(ROOT) + "/", ""))
    if len(keep) > 40:
        print(f"  （共 {len(keep)} 行，显示 40 行）")
    print(f"  （仿真用时 {time.time() - t0:.1f} s）")
    if any("SDF ERROR" in x for x in keep):               # 有解释不了的错：延迟没有全部用上，跑通了也不算
        print("  FAIL  SDF 没有读完")
        return 1
    return 0 if any("PASS" in x for x in lines) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
