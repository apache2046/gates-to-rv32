#!/usr/bin/env python3
"""把代工厂的提取网表改写成 ngspice 能读的样子，写进 build/cells.spice。

    python3 cells.py                 全部单元 → build/cells.spice（make cells）
    python3 cells.py --show inv_1    只打印一个单元
    python3 cells.py --list-sa inv_8 列出每只 N 管的 SA、SB，原文是什么就是什么（make sa）
    python3 cells.py --sa raw …      SA、SB 照抄原文（75000.2），看看不处理会怎样
    python3 cells.py --sa none …     干脆不写 SA、SB
    python3 cells.py --rc none …     把单元内部连线的寄生电容全部去掉，看看它们占多少

原网表是给另一家的工具用的，要改四处：
  1. 管子的型号：NSHORT → sky130_fd_pr__nfet_01v8，PHIGHVT → sky130_fd_pr__pfet_01v8_hvt；这两个是子电路，所以 M 开头改成 X 开头。
  2. 每只管子只留模型认得的尺寸：长、宽、扩散区的面积和周长、方块电阻，以及 SA、SB。
  3. 名字里的 # 和 % 换成下划线，$ 后面的坐标注释删掉。
  4. SA、SB（栅极到两边隔离槽的距离，微米）在原文里都加了 75000，减掉。为什么这么做，见书里“差了三成：追到一个参数”一节。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE.parents[1] / ".tools" / "pdk" / "sky130_spice" / "cells" / "cells"
MODEL = {"NSHORT": "sky130_fd_pr__nfet_01v8", "PHIGHVT": "sky130_fd_pr__pfet_01v8_hvt"}
LIBNAME = "sky130_fd_sc_hd__"


def names() -> list[str]:
    if not RAW.is_dir():
        sys.exit("没有找到提取网表。先在课程根目录运行：python3 tools/setup_spice.py")
    return sorted(p.name[len(LIBNAME):-len(".pex.spice")] for p in RAW.glob("*/*.pex.spice"))


def logical_lines(text: str) -> list[str]:
    """把 + 开头的续行接回上一行，去掉整行的注释和行尾 $ 开头的坐标。"""
    out: list[str] = []
    for t in text.splitlines():
        if t.startswith("+"):
            out[-1] += " " + t[1:].strip()
        elif t.strip() and not t.startswith("*"):
            out.append(t.rstrip())
    return [re.sub(r"\s\$.*$", "", t) for t in out]


def transistor(line: str, sa: str) -> str:
    name, d, g, s, b, model, *rest = line.split()
    p = dict(x.split("=") for x in rest)
    size = " ".join(f"{k.lower()}={p[k]}" for k in ("L", "W", "AD", "AS", "PD", "PS", "NRD", "NRS"))
    if sa == "raw":
        size += f" sa={p['SA']} sb={p['SB']}"
    elif sa != "none":
        size += f" sa={float(p['SA']) - 75000:.2f} sb={float(p['SB']) - 75000:.2f}"
    return f"X{name} {d} {g} {s} {b} {MODEL[model]} {size}"


def cell(name: str, sa: str = "fix", rc: str = "") -> str:
    """一个单元的完整网表：连线电阻的小子电路在前，单元本身在后。引脚次序和原文相同：VNB VPB 输入… VPWR 输出 VGND。"""
    folder = RAW / name.rsplit("_", 1)[0]
    first: list[str] = []
    body: list[str] = []
    for t in logical_lines((folder / f"{LIBNAME}{name}.spice").read_text(encoding="utf-8")):
        if t.startswith(".include"):
            part = logical_lines((folder / t.split('"')[1]).read_text(encoding="utf-8"))
            (first if ".pex." in t else body).extend(part)
        elif t.startswith("M"):
            body.append(transistor(t, sa))
        elif not t.startswith("D"):                 # D 是 N 阱和衬底之间的大二极管，只跨在电源和地上，和信号无关
            body.append(t)
    if rc == "none":
        first, body = ([t for t in part if t[0] not in "cC"] for part in (first, body))
    return re.sub(r"[#%]", "_", "\n".join(first + body)) + "\n"


def write(sa: str = "fix", rc: str = "") -> str:
    """生成 build/cells.spice；换了处理办法的写进另一个文件，例如 build/cells_raw.spice。返回文件名（相对本目录）。"""
    name = "build/cells" + ("" if sa == "fix" else f"_{sa}") + ("_norc" if rc == "none" else "") + ".spice"
    path = HERE / name
    path.parent.mkdir(exist_ok=True)
    text = f"* 由 cells.py 从代工厂的提取网表改写而来（SA、SB：{sa}{'，去掉寄生电容' if rc == 'none' else ''}）\n" + "".join(f"* ── {n}\n{cell(n, sa, rc)}" for n in names())
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")
    return name


def list_sa(name: str) -> None:
    rows = []
    for t in logical_lines((RAW / name.rsplit("_", 1)[0] / f"{LIBNAME}{name}.spice").read_text(encoding="utf-8")):
        if t.startswith("M") and " NSHORT " in t:
            p = dict(x.split("=") for x in t.split()[6:])
            rows.append((t.split()[0][1:], p["SA"], p["SB"]))
    rows.sort(key=lambda r: float(r[1]))
    print(f"{name} 的 {len(rows)} 只 N 管（沟道长 0.15），按 SA 从小到大")
    print("  名字        SA         SB        SA + SB")
    for n, a, b in rows:
        print(f"  {n:<8}  {a:<9}  {b:<9}  {float(a) + float(b):.1f}")


def main(argv: list[str]) -> int:
    sa = argv[argv.index("--sa") + 1] if "--sa" in argv else "fix"
    rc = argv[argv.index("--rc") + 1] if "--rc" in argv else ""
    if "--list-sa" in argv:
        list_sa(argv[argv.index("--list-sa") + 1])
        return 0
    if "--show" in argv:
        print(cell(argv[argv.index("--show") + 1], sa, rc), end="")
        return 0
    print(f"{write(sa, rc)}：{len(names())} 个单元：{' '.join(names())}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
