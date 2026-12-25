#!/usr/bin/env python3
"""写错的版本：每一份只改 ../rtl 里一个文件的一处，放在 bugs/ 里，文件名是 模块名__错在哪.sv。

    python3 -B bugs.py            每一份都交给两个测试台，看谁抓得住（make bugs）
    python3 -B bugs.py --gdb      再让 GDB 照剧本 all 用一遍它：看不看得出毛病（每一份都要编译一遍整个系统）
    python3 -B bugs.py late nosync        只做这几份
    python3 -B bugs.py --write    ../rtl 改过以后，重新生成 bugs/ 里的文件
"""
from __future__ import annotations

import subprocess
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
RTL = HERE.parent / "rtl"
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from env import tool_env  # noqa: E402

# 名字，错在哪，哪个测试台必须抓住它，[(原来的, 换成的), …]
BUGS: list[tuple[str, str, str, list[tuple[str, str]]]] = [
    ("jtag_tap__posedge", "tdo 在上升沿就变", "dtm", [
        ("always_ff @(negedge tck)\n", "always_ff @(posedge tck)\n")]),
    ("jtag_dtm__sticky", "来早了的那一趟作废，但是不记着，下一趟照做", "dtm", [
        ("        else if (capture && ir == IR_DMI)                           stat <= stat_now;\n", ""),
        ("stat == OK && (dr", "!busy && (dr")]),
    ("dmi_cdc__late", "数据摆好以后，隔一拍才翻 req", "dtm", [
        ("    logic        req, ack_t, hold_write;\n", "    logic        req, ack_t, hold_write, go;\n"),
        ("    always_ff @(posedge tck)\n        if (start) begin\n", "    always_ff @(posedge tck) begin\n        go <= start;\n        if (go) req <= ~req;\n        if (start) begin\n"),
        ("            hold_wdata <= wdata;\n            req        <= ~req;\n        end\n", "            hold_wdata <= wdata;\n        end\n    end\n")]),
    ("dmi_cdc__nohold", "不另外存一份，让对面直接来看移位寄存器", "dtm", [
        ("            hold_write <= write;\n", ""), ("            hold_wdata <= wdata;\n", ""),
        ("            dmi_write <= hold_write;\n            dmi_addr  <= last_addr;\n            dmi_wdata <= hold_wdata;\n",
         "            dmi_write <= write;\n            dmi_addr  <= addr;\n            dmi_wdata <= wdata;\n"),
        ("    logic        req, ack_t, hold_write;\n    logic [31:0] hold_wdata;\n", "    logic        req, ack_t;\n")]),
    ("dmi_cdc__nosync", "req 不过同步器，直接拿来比", "dtm", [
        ("    dbg_sync2 u_req (.clk(clk), .d(req), .q(req_c));\n", "    assign req_c = req;\n")]),
    ("dmi_cdc__rdata", "先翻 ack，下一拍才把结果放好", "dtm", [
        ("    logic ack, req_c;\n", "    logic ack, req_c, late;\n"),
        ("    always_ff @(posedge clk) begin\n", "    always_ff @(posedge clk) begin\n        late <= dmi_valid;\n        if (late) rdata <= dmi_rdata;\n"),
        ("            rdata     <= dmi_rdata;         // 和 ack 同一个沿：对面看见 ack 的时候，结果已经稳了\n", "")]),
    ("debug_module__cmderr", "没有这个 CSR 的时候，cmderr 报 2（不支持），不是 3（异常）", "dm", [
        ("E_EXCEPTION = 3'd3", "E_EXCEPTION = 3'd2")]),
    ("debug_module__pulse", "haltreq 只举一个周期", "dm", [
        ("        dbg_resumereq <= 1'b0;\n", "        dbg_resumereq <= 1'b0;\n        dbg_haltreq   <= 1'b0;\n")]),
    ("debug_module__ack", "一收到放开的请求就报告 resumeack，不等处理器真的动", "dm", [
        ("                    resumeack     <= 1'b0;\n", "                    resumeack     <= 1'b1;\n")]),
    ("debug_module__busy", "命令没做完就来读 data0，不报错", "dm", [
        ("    assign collide   = busy && (hit_data0 || hit_data1\n                       || (wr && (dmi_addr == COMMAND || dmi_addr == ABSTRACTCS || dmi_addr == ABSTRACTAUTO)));",
         "    assign collide   = busy && wr && (dmi_addr == COMMAND || dmi_addr == ABSTRACTCS || dmi_addr == ABSTRACTAUTO);")]),
    ("debug_module__postinc", "地址总是加 4，不管这次读写几个字节", "dm", [
        ("data1 <= data1 + (32'd1 << size);", "data1 <= data1 + 32'd4;")]),
    ("debug_sba__lane", "窄的读，字节没有挪到最低位", "dm", [
        ("data    <= m_rsp.r_data >> {address[1:0], 3'b000};", "data    <= m_rsp.r_data;")]),
    # 下面两份错在顶层的连线上。两个测试台考的都是单个部件，看不到顶层：只有真的连起来才知道
    ("jtag_debug__nohalt", "haltreq 忘了接出去", "", [
        ("    debug_module u_dm (\n        .clk, .rst, .ndmreset,", "    assign dbg_haltreq = 1'b0;\n    debug_module u_dm (\n        .clk, .rst, .ndmreset,"),
        (".dbg_haltreq, .dbg_resumereq,", ".dbg_haltreq(), .dbg_resumereq,")]),
    ("jtag_debug__noclk", "过桥的 clk 那一边没有时钟", "", [
        ("                   .clk, .rst, .dmi_valid,", "                   .clk(1'b0), .rst, .dmi_valid,")]),
]


def broken(name: str, what: str, edits: list[tuple[str, str]]) -> str:
    text = (RTL / f"{name.split('__')[0]}.sv").read_text(encoding="utf-8")
    for old, new in edits:
        if text.count(old) != 1:
            raise SystemExit(f"bugs.py：{name} 要改的那一处在 ../rtl 里找到 {text.count(old)} 次：{old.strip()[:80]}")
        text = text.replace(old, new)
    return f"// 故意写错的版本：{what}\n" + text


def pad(s: str, width: int) -> str:
    return s + " " * (width - sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s))


def bench(unit: str, name: str) -> tuple[bool, str]:
    p = subprocess.run(["make", "-s", f"sim-{unit}", *([f"SWAP=bugs/{name}.sv"] if name else [])], cwd=HERE, env=tool_env(),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
    why = next((line.split("FAIL  ", 1)[1] for line in p.stdout.splitlines() if "FAIL  " in line), "" if p.returncode == 0 else p.stdout[-300:])
    return p.returncode != 0, why


def main(argv: list[str]) -> int:
    texts = {name: broken(name, what, edits) for name, what, _, edits in BUGS}
    if "--write" in argv:
        (HERE / "bugs").mkdir(exist_ok=True)
        for name, text in texts.items():
            (HERE / "bugs" / f"{name}.sv").write_text(text, encoding="utf-8")
        print(f"写好 {len(texts)} 个文件")
        return 0
    stale = [n for n, t in texts.items() if not (HERE / "bugs" / f"{n}.sv").exists() or (HERE / "bugs" / f"{n}.sv").read_text(encoding="utf-8") != t]
    if stale:
        print(f"FAIL  bugs/ 里的 {'、'.join(stale)} 和 ../rtl 对不上了，先运行 python3 -B bugs.py --write")
        return 1

    ok = True
    gdb = "--gdb" in argv
    print(pad("写错的版本", 24) + pad("测试台", 8) + (pad("GDB 用起来", 12) if gdb else "") + "错在哪")
    chosen = [a for a in argv if not a.startswith("-")]
    for name, what, unit, _ in BUGS:
        if (not unit and not gdb) or (chosen and name.split("__")[1] not in chosen):
            continue
        caught, why = bench(unit, name) if unit else (False, "")
        ok &= caught or not unit
        seen = ""
        if gdb:
            p = subprocess.run([sys.executable, "-B", "session.py", "all", "--check", f"swap=debug/bugs/{name}.sv"], cwd=HERE, env=tool_env(),
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            seen = "一切正常" if p.returncode == 0 else "不对劲"
        print(pad(name, 24) + pad("抓住" if caught else "漏掉" if unit else "考不到", 8) + (pad(seen, 12) if gdb else "") + what, flush=True)
        if "--why" in argv:
            print(" " * 24 + why)
    print("CHECK PASS：每一份都被测试台抓住" if ok else "FAIL  有漏掉的")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
