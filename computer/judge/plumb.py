#!/usr/bin/env python3
"""练习 status 要知道 Caps Lock 是不是开着。这件事只有键盘接收器知道，它和画面之间隔着三层模块，所以要穿一根线：

    ps2_kbd ──caps_on──► g1_soc ──caps──► term ──caps──► vga_text（你写的那一份）

原来的文件不动，加了线的三份写到 -o 目录里，编译的时候顶替原来的。--show 打印改了哪几行；--kbd 用你自己写的接收器。
"""
import argparse
from pathlib import Path

RTL = Path(__file__).resolve().parents[1] / "rtl"
EDITS = {
    "ps2_kbd": [("    output logic       bad                   // 高一个周期：收到一帧坏的，扔掉了",
                 "    output logic       bad,                  // 高一个周期：收到一帧坏的，扔掉了\n    output logic       caps_on               // Caps Lock 开着"),
                ("    assign code = sh[8:1];\n", "    assign code = sh[8:1];\n    assign caps_on = caps;\n")],
    "g1_soc": [("    logic [7:0] row, col, kbd_data, say_data;\n", "    logic [7:0] row, col, kbd_data, say_data;\n    logic       caps_on;\n"),
               (".tick, .ask, .row, .col,\n        .hs(vga_hs)", ".tick, .ask, .row, .col, .caps(caps_on),\n        .hs(vga_hs)"),
               (".ready(kbd_ready), .bad(kbd_bad)\n", ".ready(kbd_ready), .bad(kbd_bad), .caps_on\n")],
    "term": [("    output logic [7:0]  col,\n", "    output logic [7:0]  col,\n    input  logic        caps,\n"),
             (".clk, .rst, .phase, .addr(scan_addr)", ".clk, .rst, .caps, .phase, .addr(scan_addr)")],
}

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("-o", dest="out", type=Path, default=None)
ap.add_argument("--kbd", type=Path, default=RTL / "ps2_kbd.sv")
ap.add_argument("--show", action="store_true")
a = ap.parse_args()
for name, edits in EDITS.items():
    path = a.kbd if name == "ps2_kbd" else RTL / f"{name}.sv"
    text = path.read_text(encoding="utf-8")
    for old, new in edits:
        if text.count(old) != 1:
            raise SystemExit(f"plumb.py：{path.name} 里有 {text.count(old)} 处“{old.strip()[:50]}”，应当正好一处")
        text = text.replace(old, new)
        if a.show:
            added = [t for t in new.split("\n") if t.strip() and t not in old.split("\n")]
            print(f"{name}.sv", *(f"  + {t.strip()}" for t in added), sep="\n")
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        f = a.out / f"{name}.sv"
        if not f.exists() or f.read_text(encoding="utf-8") != text:
            f.write_text(text, encoding="utf-8")
