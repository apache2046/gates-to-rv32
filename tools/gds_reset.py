"""上电复位：同一份代码，在 FPGA 上能用，在芯片上呢？只用标准库；综合用 Yosys，仿真用 Icarus Verilog。

    python3 tools/gds_reset.py asic/gds/reset/por_init.sv        靠触发器初值的写法
    python3 tools/gds_reset.py asic/gds/reset/por_pin.sv         从引脚来的写法

做四件事：仿真 RTL；综合到 sky130，看用了什么触发器；用工艺库的模型仿真网表；
再把触发器换成“上电时停在 0 或 1，说不准”的，把每一种上电状态都试一遍。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import ROOT, tool_env  # noqa: E402
from gds import BUILD, GDS  # noqa: E402
from gds_sim import CELLS  # noqa: E402
from setup_gds import PDK, PDK_ROOT  # noqa: E402

LIB = PDK_ROOT / PDK / "libs.ref" / "sky130_fd_sc_hd" / "lib" / "sky130_fd_sc_hd__tt_025C_1v80.lib"
TB = GDS / "reset" / "tb_reset.sv"
FLOP = {   # 触发器去掉驱动强度以后的名字 → 沿到来时做什么（只列综合会用到的几种）
    "dfxtp": "always @(posedge CLK) q <= D;",
    "edfxtp": "always @(posedge CLK) if (DE) q <= D;",
    "dfrtp": "always @(posedge CLK or negedge RESET_B) if (!RESET_B) q <= 1'b0; else q <= D;",
    "dfstp": "always @(posedge CLK or negedge SET_B) if (!SET_B) q <= 1'b1; else q <= D;",
}


def sh(cmd: list[str], cwd: Path) -> str:
    r = subprocess.run(cmd, cwd=cwd, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    if r.returncode:
        sys.exit("出错：" + " ".join(cmd[:2]) + "\n" + (r.stdout + r.stderr).strip()[-1500:])
    return r.stdout + r.stderr


def simulate(work: Path, name: str, args: list[str], files: list[Path]) -> list[dict]:
    exe = work / f"{name}.vvp"
    sh(["iverilog", "-g2012", "-o", str(exe), "-s", "tb_reset", f"-I{work}", *args, *map(str, files), str(TB)], work)
    out = sh(["vvp", "-n", str(exe)], work)
    return [dict(zip(("state", "held", "unknown"), map(int, m))) for m in re.findall(r"STATE (\d+) HELD (\d+) UNKNOWN (\d+)", out)]


def study(src: Path, quiet: bool = False) -> int:
    """返回：多少种上电状态下，一个周期的复位都没有。"""
    say = (lambda *_: None) if quiet else print
    work = BUILD / "reset" / src.stem
    work.mkdir(parents=True, exist_ok=True)
    pin = ["-DHAS_PIN"] if "rst_pin_n" in src.read_text(encoding="utf-8") else []
    r = simulate(work, "rtl", pin, [src])[0]
    say(f"1. 仿真 RTL：复位 {r['held']} 个周期")

    net, js = work / "net.v", work / "net.json"
    log = sh(["yosys", "-p", f"read_verilog -sv {src}; synth -top por -flatten; dfflibmap -liberty {LIB}; abc -liberty {LIB}; opt_clean -purge; rename -enumerate; write_verilog -noattr {net}; write_json {js}"], work)
    init = re.findall(r"^\s*Set init value: .*$", log, re.M)
    mod = json.loads(js.read_text())["modules"]["por"]
    cells = mod["cells"]
    flops = {n: c for n, c in cells.items() if re.sub(r"_\d+$", "", c["type"].split("__")[-1]) in FLOP}
    kinds = sorted({c["type"] for c in flops.values()})
    say(f"2. 综合到 sky130：{len(cells)} 个单元，其中触发器 {len(flops)} 个")
    for k in kinds:
        lib = LIB.read_text(encoding="utf-8")
        blk = lib[lib.index(f'cell ("{k}")'):]
        blk = blk[:blk.index("\n    cell (", 10)] if "\n    cell (" in blk[10:] else blk
        pins = [p for p in re.findall(r'^\s{8}pin \("(\w+)"\)', blk, re.M)]
        say(f"   {k.split('__')[-1]} × {sum(c['type'] == k for c in flops.values())}，引脚 {' '.join(pins)}")
    if init:
        say(f"   Yosys 读到了代码里的初值（{init[0].strip()}），可是没有哪个单元收得下它")

    r = simulate(work, "gate", pin + ["-DFUNCTIONAL", "-DUNIT_DELAY=#0.1"], [CELLS / "primitives.v", CELLS / "sky130_fd_sc_hd.v", net])[0]
    say("3. 仿真网表，用工艺库的模型：" + (f"rst 从头到尾是 x（{r['unknown']} 个周期）" if r["unknown"] == 40 else f"复位 {r['held']} 个周期" + (f"，x 有 {r['unknown']} 个周期" if r["unknown"] else "")))

    # 触发器换成上电停在 0 或 1 的；第 k 个触发器取状态号的第 k 位。次序照它的 Q 接的线名排
    text = net.read_text(encoding="utf-8")
    models = "`timescale 1ns/1ps\n"
    for k in kinds:
        ps = sorted({p for c in flops.values() if c["type"] == k for p in c["connections"] if p != "Q"})
        models += f"module flop_{k.split('__')[-1]} (output Q, input {', '.join(ps)});\n    reg q;\n    assign Q = q;\n    {FLOP[re.sub(r'_[0-9]+$', '', k.split('__')[-1])]}\nendmodule\n"
        text = text.replace(k + " ", f"flop_{k.split('__')[-1]} ")
    (work / "net_any.v").write_text(models + text, encoding="utf-8")
    bit = {b: (n, i) for n, v in mod["netnames"].items() if not v.get("hide_name") for i, b in enumerate(v["bits"])}
    order = sorted(flops, key=lambda n: bit.get(flops[n]["connections"]["Q"][0], ("~", 0)))
    ref = (lambda n: f"dut.{n}" if re.fullmatch(r"[A-Za-z_]\w*", n) else f"dut.\\{n} ")
    (work / "powerup.svh").write_text(f"localparam int STATES = {1 << len(order)};\ntask powerup(input int v);\n"
                                      + "".join(f"    {ref(n)}.q = v[{k}];\n" for k, n in enumerate(order)) + "endtask\n", encoding="utf-8")
    rows = simulate(work, "any", pin + ["-DSTATES", "-DFUNCTIONAL", "-DUNIT_DELAY=#0.1"], [CELLS / "primitives.v", CELLS / "sky130_fd_sc_hd.v", work / "net_any.v"])
    bad = [r["state"] for r in rows if r["held"] == 0]
    say(f"4. 真的通电：{len(order)} 个触发器各停在 0 或 1，{len(rows)} 种状态全试一遍")
    say("   上电停在      " + "".join(f"{r['state']:>4}" for r in rows))
    say("   复位几个周期  " + "".join(f"{r['held']:>4}" for r in rows))
    say(f"{'FAIL' if bad else 'PASS'}  {src.name}：" + (f"{len(rows)} 种上电状态里有 {len(bad)} 种一个周期的复位都没有" if bad else "不管触发器上电时停在哪里，都有复位"))
    return len(bad)


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    f = Path(argv[0])
    return 1 if study((f if f.exists() else ROOT / f).resolve()) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
