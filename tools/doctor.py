"""`make doctor` —— 检查课程用到的每件工具能否启动。

每件工具一行：状态、命令名、版本、用途。加 -v 再打印它的安装位置。
缺少必需工具时退出状态为 1。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import ROOT, tool_env, which  # noqa: E402

# (命令, 取版本的参数, 版本号的正则, 是否必需, 用途)
TOOLS = [
    ("iverilog", ["-V"], r"version ([\d.]+(?: \(\w+\))?)", True, "事件驱动的四态仿真（主力仿真器）"),
    ("vvp", ["-V"], r"version ([\d.]+(?: \(\w+\))?)", True, "Icarus Verilog 的运行时"),
    ("verilator", ["--version"], r"Verilator ([\d.]+)", True, "lint、两态高速仿真、覆盖率"),
    ("yosys", ["-V"], r"Yosys ([\d.+]+)", True, "综合：把 RTL 变成门和触发器"),
    ("netlistsvg", [], None, False, "把 Yosys 网表画成原理图"),
    ("sby", ["--version"], r"SBY (v?[\w.-]+)", True, "SymbiYosys，形式验证前端"),
    ("yosys-smtbmc", [], None, True, "形式验证的 SMT 驱动"),
    ("boolector", ["--version"], r"([\d.]+)", True, "SMT 求解器"),
    ("yices-smt2", ["--version"], r"Yices ([\d.]+)", True, "SMT 求解器"),
    ("z3", ["--version"], r"version ([\d.]+)", True, "SMT 求解器"),
    ("nextpnr-ice40", ["--version"], r"Version (?:nextpnr-)?([\w.-]+)\)", True, "iCE40 布局布线与时序分析"),
    ("nextpnr-ecp5", ["--version"], r"Version (?:nextpnr-)?([\w.-]+)\)", False, "ECP5 布局布线"),
    ("icepack", [], None, False, "生成 iCE40 位流"),
    ("icetime", [], None, False, "iCE40 静态时序分析"),
    ("gtkwave", ["--version"], r"Analyzer v([\w.-]+)", False, "交互式波形查看"),
    ("surfer", ["--version"], r"([\d.]+)", False, "交互式波形查看（另一个选择）"),
    ("riscv64-elf-gcc", ["--version"], r"\) ([\d.]+)", False, "把 C 编译成 RV32 机器码（Homebrew 的名字）"),
    ("riscv64-unknown-elf-gcc", ["--version"], r"\) ([\d.]+)", False, "把 C 编译成 RV32 机器码（apt 的名字）"),
    ("riscv-none-elf-gcc", ["--version"], r"\) ([\d.]+)", False, "把 C 编译成 RV32 机器码（xPack 的名字）"),
    ("make", ["--version"], r"Make ([\d.]+)", True, "按章节组织命令"),
    ("python3", ["--version"], r"Python ([\d.]+)", True, "汇编器、参考模型、建站脚本"),
]


def version_of(cmd: str, args: list[str], pattern: str | None) -> str:
    if not args:
        return "已安装"
    try:
        run = subprocess.run([cmd, *args], capture_output=True, text=True, timeout=60, env=tool_env())
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"无法启动：{exc}"
    m = re.search(pattern, run.stdout + "\n" + run.stderr) if pattern else None
    return m.group(1) if m else "已安装"


def collect() -> list[dict]:
    rows = []
    for cmd, args, pattern, required, purpose in TOOLS:
        path = which(cmd)
        rows.append({"tool": cmd, "path": path, "required": required, "purpose": purpose,
                     "version": version_of(cmd, args, pattern) if path else None})
    return rows


def pad(text: str, width: int) -> str:
    """Left-justify to a display width; CJK characters take two columns."""
    used = sum(2 if ord(ch) > 0x2e80 else 1 for ch in text)
    return text + " " * max(width - used, 1)


def main() -> int:
    rows = collect()
    verbose = "-v" in sys.argv
    missing = 0
    for row in rows:
        if row["path"]:
            print(f"  ok    {pad(row['tool'], 25)}{pad(row['version'], 23)}{row['purpose']}")
            if verbose:
                print("        " + row["path"].replace(str(ROOT), "."))
        else:
            missing += row["required"]
            print(f"  {'缺少' if row['required'] else '可选'}  {pad(row['tool'], 25)}{pad('-', 23)}{row['purpose']}")
    if "--json" in sys.argv:
        out = ROOT / "build" / "doctor.json"
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n必需的工具都已就绪。" if not missing else f"\n缺少 {missing} 个必需工具，见教程第 1 章的安装说明。")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
