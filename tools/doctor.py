#!/usr/bin/env python3
"""逐个启动课程用到的工具，打印版本，缺什么就说怎么装。

    python3 tools/doctor.py          检查第一章要用的，后面的只列个数
    python3 tools/doctor.py --all    全部列出来，缺什么就说怎么装
    python3 tools/doctor.py --json   给别的脚本用

工具按“从哪一章开始用”分组：刚开始只需要第一组全部打勾。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import LOCAL, ROOT, riscv_prefix, tool_env, which  # noqa: E402

BASE = "python3 tools/setup.py"
KICAD = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"             # macOS 上它不在 PATH 里
# 分组, 工具名, 取版本的命令, 版本的正则, 用途, 怎么装
TOOLS = [
    ("从第一章起", "python3", ["python3", "--version"], r"Python (\S+)", "随课脚本", "系统自带，或到 python.org 下载（3.9 以上）"),
    ("从第一章起", "make", ["make", "--version"], r"GNU Make (\S+)", "按 Makefile 运行实验", "macOS：xcode-select --install；Ubuntu：sudo apt install make"),
    ("从第一章起", "g++", ["g++", "--version"], r"(\d+\.\d+\.\d+)", "编译 Verilator 生成的 C++", "macOS：xcode-select --install；Ubuntu：sudo apt install build-essential"),
    ("从第一章起", "iverilog", ["iverilog", "-V"], r"Icarus Verilog version (\S+)", "仿真", BASE),
    ("从第一章起", "verilator", ["verilator", "--version"], r"Verilator (\S+)", "静态检查、高速仿真", BASE),
    ("从第一章起", "yosys", ["yosys", "-V"], r"Yosys (\S+)", "综合", BASE),
    ("从第一章起", "netlistsvg", ["netlistsvg", "--help"], r"", "把网表画成原理图", "先装 Node.js，再运行 " + BASE),
    ("从第一章起", "surfer", ["surfer", "--version"], r"surfer (\S+)", "看波形（没有它就用 gtkwave）", "https://surfer-project.org ；macOS：brew install surfer"),
    ("从第一章起", "gtkwave", ["gtkwave", "--version"], r"GTKWave Analyzer v?(\S+)", "看波形", BASE),
    ("时序与 FPGA", "nextpnr-ice40", ["nextpnr-ice40", "--version"], r"Version (?:nextpnr-)?([\d.]+)", "布局布线（iCE40）", BASE),
    ("时序与 FPGA", "nextpnr-ecp5", ["nextpnr-ecp5", "--version"], r"Version (?:nextpnr-)?([\d.]+)", "布局布线（ECP5）", BASE),
    ("时序与 FPGA", "openFPGALoader", ["openFPGALoader", "--Version"], r"v(\S+)", "把位流下载到板子", BASE),
    ("验证", "sby", ["sby", "--version"], r"v?([\d.]+\S*)", "形式验证", BASE),
    ("验证", "eqy", ["eqy", "--version"], r"v?([\d.]+\S*)", "等价性检查", BASE),
    ("验证", "z3", ["z3", "--version"], r"version (\S+)", "约束求解", BASE),
    ("验证", "cocotb", ["cocotb-config", "--version"], r"([\d.]+\d)", "用 Python 写测试台", BASE),
    ("C 程序与调试", "riscv-gcc", None, r"\) (\S+)", "把 C 编译成 RV32 指令", BASE + " --riscv"),
    ("C 程序与调试", "openocd", ["openocd", "--version"], r"Debugger ([\d.]+)", "连接调试接口", BASE),
    ("芯片", "sta", ["sta", "-version"], r"(\S+)", "静态时序分析 OpenSTA", BASE + " --sta"),
    ("芯片", "ngspice", ["ngspice", "--version"], r"ngspice-(\S+)", "晶体管级仿真", "macOS：brew install ngspice；Ubuntu：sudo apt install ngspice"),
    ("电路板", "KiCad", [KICAD if Path(KICAD).exists() else "kicad-cli", "version"], r"(\d+\.\d+\.\d+)", "画原理图和电路板", "https://www.kicad.org/download/ ，10 以上的版本，按提示装进“应用程序”"),
]
# 分组, 名字, 装好以后有的目录, 用途, 怎么装
DATA = [
    ("验证", "UVM", LOCAL / "uvm", "UVM 的参考实现", BASE + " --uvm"),
    ("验证", "cocotbext-axi", LOCAL / "cocotbext", "cocotb 的总线模型", BASE + " --cocotb"),
    ("C 程序与调试", "FreeRTOS", LOCAL / "freertos", "移植到自己的处理器上", BASE + " --freertos"),
    ("C 程序与调试", "Linux 镜像", LOCAL / "linux", "在自己的处理器上启动", BASE + " --linux"),
    ("C 程序与调试", "开源处理器", LOCAL / "cores", "读别人的代码", BASE + " --cores"),
    ("芯片", "sky130 工艺库", LOCAL / "pdk" / "sky130_fd_sc_hd", "130 nm 标准单元库", BASE + " --pdk"),
    ("芯片", "sky130 晶体管", LOCAL / "pdk" / "sky130_spice", "SPICE 模型和单元网表", BASE + " --spice"),
    ("芯片", "ICsprout55", LOCAL / "pdk" / "icsprout55", "55 nm 标准单元库", BASE + " --ics55"),
    ("芯片", "IHP SG13G2", LOCAL / "pdk" / "ihp_sg13g2", "130 nm 标准单元库", BASE + " --ihp"),
    ("芯片", "ASAP7", LOCAL / "pdk" / "asap7", "7 nm 预测工艺的单元库", BASE + " --asap7"),
    ("芯片", "LibreLane", LOCAL / "librelane" / "venv", "从网表到版图", BASE + " --gds"),
    ("芯片", "SG13G2 全套", LOCAL / "librelane" / "pdk" / "ciel" / "ihp-sg13", "整颗芯片：焊盘、SRAM、规则", BASE + " --chip"),
]


# 有的 Icarus 版本（例如 2026 年 12 月的开发版）里，always_comb 只读了某个信号的一部分时，输入稳定下来以后仍可能留着旧值。
# 没有任何警告，结果却是错的，所以这里真的跑一遍：同一个式子用 assign 和 always_comb 各写一份，两千组随机输入必须处处相同。
ALWAYS_COMB = """module t;
    logic [3:0] mem [4]; logic [1:0] ia = 0, ib = 0; logic sel = 0, op = 0; logic [3:0] imm = 0, a, b, y, want; logic [4:0] sum; int bad = 0;
    assign a = mem[ia]; assign b = sel ? imm : mem[ib]; assign sum = {1'b0, a} + {1'b0, b};
    always_comb begin if (op) y = a ^ b; else y = {3'b0, sum[2]}; end
    assign want = op ? a ^ b : {3'b0, sum[2]};
    initial begin
        for (int i = 0; i < 4; i++) mem[i] = 4'(i * 7 + 1);
        repeat (2000) begin #5 {ia, ib, sel, op, imm} = 10'($urandom); #5 if (y !== want) bad++; end
        $display("bad=%0d", bad);
    end
endmodule
"""


def icarus_ok() -> bool | None:
    """True 正常；False 会算错；None 没法检查。"""
    with tempfile.TemporaryDirectory() as d:
        src, out = Path(d) / "t.sv", Path(d) / "t.vvp"
        src.write_text(ALWAYS_COMB, encoding="utf-8")
        try:
            subprocess.run(["iverilog", "-g2012", "-o", str(out), str(src)], capture_output=True, env=tool_env(), timeout=60, check=True)
            r = subprocess.run(["vvp", "-n", str(out)], capture_output=True, text=True, env=tool_env(), timeout=60)
        except (OSError, subprocess.SubprocessError):
            return None
    m = re.search(r"bad=(\d+)", r.stdout)
    return m.group(1) == "0" if m else None


def probe(cmd: list[str], rx: str) -> str | None:
    if not which(cmd[0]):
        return None
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, env=tool_env(), timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode in (126, 127):               # 文件在，但是跑不起来：比如 netlistsvg 找不到 node
        return None
    m = re.search(rx, r.stdout + r.stderr) if rx else None
    return m.group(1) if m and m.groups() else "可用"


def collect() -> list[dict]:
    out = []
    for group, name, cmd, rx, use, how in TOOLS:
        if name == "riscv-gcc":
            pre = riscv_prefix()
            ver = probe([pre + "gcc", "--version"], rx) if pre else None
        else:
            ver = probe(cmd, rx)
        out.append({"group": group, "tool": name, "version": ver, "use": use, "how": how})
    for group, name, path, use, how in DATA:
        out.append({"group": group, "tool": name, "version": "已安装" if path.is_dir() else None, "use": use, "how": how})
    order = list(dict.fromkeys(t[0] for t in TOOLS))
    return sorted(out, key=lambda r: order.index(r["group"]))


def width(s: str) -> int:
    return sum(2 if ord(c) > 0x2e80 else 1 for c in s)


def main() -> int:
    rows = collect()
    if "--json" in sys.argv:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return 0
    group, full, later = "", "--all" in sys.argv, {}
    for r in rows:
        if r["group"] != rows[0]["group"] and not full:
            later.setdefault(r["group"], []).append(r)
            continue
        if r["group"] != group:
            group = r["group"]
            print(f"\n【{group}】")
        mark, ver = ("✓", r["version"]) if r["version"] else ("—", "还没装")
        line = f'  {mark} {r["tool"]}{" " * (18 - width(r["tool"]))}{ver}{" " * max(1, 18 - width(ver))}{r["use"]}'
        print(line + ("" if r["version"] else f'\n      安装：{r["how"]}'))
    if later:
        print("\n以后才用到的（加 --all 看细节，缺的怎样安装也写在那里）：")
        for g, rs in later.items():
            miss = [r["tool"] for r in rs if not r["version"]]
            print(f"  {g}：" + (f"还没装 {len(miss)} 样，{'、'.join(miss)}" if miss else f"{len(rs)} 样都有了"))
    if " " in str(ROOT):
        print(f"\nFAIL  课程文件夹的路径里有空格，make 会找不到工具，请挪到没有空格的地方：{ROOT}")
        return 1
    first = [r for r in rows if r["group"] == "从第一章起" and not r["version"] and r["tool"] not in ("surfer", "gtkwave", "netlistsvg")]
    viewer = any(r["version"] for r in rows if r["tool"] in ("surfer", "gtkwave"))
    ok = not first and viewer
    if any(r["tool"] == "iverilog" and r["version"] for r in rows) and icarus_ok() is False:
        print("\nFAIL  这个版本的 Icarus 会算错 always_comb（只读了信号的一部分时可能留着旧值），仿真结果不可信。"
              "\n      换成写书时用的版本：删掉 .tools/oss-cad-suite，重新运行 python3 tools/setup.py")
        return 1
    art = next(r["version"] for r in rows if r["tool"] == "netlistsvg")
    print("\n" + ("PASS  第一章要用的工具都齐了" + ("" if art else "（netlistsvg 只管画原理图，以后再补也行）") if ok else "FAIL  第一章还缺：" + "、".join([r["tool"] for r in first] + ([] if viewer else ["surfer 或 gtkwave"]))))
    if not ok:
        print(f"课程目录：{ROOT}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
