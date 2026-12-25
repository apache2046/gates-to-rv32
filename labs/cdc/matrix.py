#!/usr/bin/env python3
"""bugs/ 里每一个写错的版本，各种工具谁看得见（make matrix）。

    python3 matrix.py            把每种工具都跑一遍，打印一张表；--json 给别的脚本用

    普通仿真      make sim-NAME                 测试台报错算“抓住”
    加上硬币      make sim-NAME META=1          同一个测试台，触发器换成会抛硬币的模型
    静态检查      make lint-NAME                Verilator -Wall 有警告就算
    时序分析      综合成 sky130 门级网表，只声明时钟周期（10 ns 和 7 ns）；OpenSTA 报出了对的版本没有的违例才算
    结构检查      tools/cdccheck.py 报出了对的版本没有的问题才算
    换个用法      前面都没抓住的，换一组参数再仿真：对面慢得多，或者中途把时钟停掉
对的版本也全部跑一遍，仿真和静态检查必须全都干净：不然一个见谁都报错的工具，看上去就像什么都抓得住。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "build" / "matrix"                     # 每个版本的网表、脚本、仿真都放在这里
sys.path.insert(0, str(ROOT / "tools"))
import cdccheck  # noqa: E402
from env import tool_env  # noqa: E402

# 设计，写错的版本，错在哪里，换个用法
BUGS = [("onehot", "onehot_raw", "异步信号没有同步，直接进了状态机", ""),
        ("both_cross", "both_comb", "同步器前面有一个与门", ""),
        ("sel_cross", "sel_each", "两根选择线，各过各的同步器", ""),
        ("cnt_cross", "cnt_bin", "二进制计数值一位一位地过去", ""),
        ("pulse_sync", "pulse_naive", "把脉冲本身送进同步器", ""),
        ("cdc_hs", "hs_timer", "握手没有确认，数 8 个周期就当对面收到了", "+tr=33 +pop=100"),
        ("cdc_hs", "hs_late", "数据先写好，下一个周期才发请求", "+stop=13 +n=40"),
        ("afifo", "afifo_bin", "FIFO 的指针没有换成格雷码", ""),
        ("afifo", "afifo_early", "FIFO 的指针比数据早走一个周期", "+tw=10 +tr=3"),
        ("clkmux", "clkmux_naive", "用二选一切换时钟", ""),
        ("ring_top", "ring_raw", "异步复位直接来自引脚", ""),
        ("rdc_top", "rdc_raw", "看门狗随时可以复位一半的触发器", "")]
TOOLS = ["普通仿真", "加上硬币", "静态检查", "时序分析", "结构检查", "换个用法"]


def make(*args: str) -> tuple[int, str]:
    r = subprocess.run(["make", "-s", *args], cwd=HERE, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    return r.returncode, r.stdout


def structure(top: str, dut: str) -> set[tuple]:
    net = OUT / f"{Path(dut or top).stem}.json"
    make(f"cdc-{top}", *([f"DUT={dut}"] if dut else []), f"CDCJSON={net}")
    pins = make("print-async", f"TOP={top}")[1].strip()
    found, _ = cdccheck.check(cdccheck.Net(str(net), top, [p for p in pins.split(",") if p]))
    return {f[:3] for f in found if f[0] != "已同步"}


def slack(top: str, name: str, files: list[str]) -> float:
    """只声明时钟周期，别的什么都不说：最差的建立 / 恢复时间余量（ns）；一条路径都没有时是一个很大的数。"""
    table = OUT / f"{name}.txt"
    table.write_text(f"cdcm_{name} | {top} | {' '.join('labs/cdc/' + f for f in files)} | | {name}\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "-B", str(ROOT / "tools/asic.py"), "synth", f"cdcm_{name}", "--table", str(table), "--where"], env=tool_env(), capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stdout + r.stderr)
    lib = ROOT / ".tools/pdk/sky130_fd_sc_hd/timing/sky130_fd_sc_hd__tt_025C_1v80.lib"
    tcl = OUT / f"{name}.tcl"
    tcl.write_text(f"read_liberty {lib}\nread_verilog {ROOT / r.stdout.strip()}\nlink_design {top}\n"
                   "foreach {c t} {clk 10 clk_a 10 clk_b 7 wclk 10 rclk 7} { if {[llength [get_ports -quiet $c]]} { create_clock -name $c -period $t [get_ports $c] } }\n"
                   'puts "SLACK [worst_slack -max]"\n', encoding="utf-8")
    r = subprocess.run([str(ROOT / ".tools/opensta/bin/sta"), "-no_splash", "-no_init", "-exit", str(tcl)], capture_output=True, text=True)
    m = re.search(r"^SLACK (\S+)$", r.stdout, re.M)
    return float(m[1]) if m else sys.exit(r.stdout + r.stderr)


def run(top: str, bug: str = "", how: str = "") -> dict:
    """五种工具都跑一遍。bug 为空时跑对的版本。"""
    dut, name = [f"DUT=bugs/{bug}.sv"] if bug else [], bug or top
    files = make("print-deps", f"TOP={top}")[1].split() + [f"bugs/{bug}.sv" if bug else f"{top}.sv"]
    sim = lambda *a: make(f"sim-{top}", *dut, f"B=build/matrix/{name}", *a)[0] != 0
    return {"plain": sim(), "coin": sim("META=1"), "lint": make(f"lint-{top}", *dut)[0] != 0, "slack": slack(top, name, files),
            "found": structure(top, f"bugs/{bug}.sv" if bug else ""), "how": sim("META=1", f"PLUS={how}") if how else None}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    tops = sorted({b[0] for b in BUGS})
    with ThreadPoolExecutor(2) as pool:
        good = dict(zip(tops, pool.map(run, tops)))
        bad = list(pool.map(lambda b: run(b[0], b[1], b[3]), BUGS))
    rows = []
    for (top, bug, what, how), r in zip(BUGS, bad):
        g = good[top]
        rows.append([bug, what, [r["plain"], r["coin"], r["lint"], r["slack"] < 0 <= g["slack"], bool(r["found"] - g["found"]), r["how"]], how])
    noisy = [t for t, g in good.items() if g["plain"] or g["coin"] or g["lint"]]
    alarm = {t: g["slack"] for t, g in good.items() if g["slack"] < 0}
    if "--json" in sys.argv:
        print(json.dumps({"tools": TOOLS, "rows": rows, "alarm": alarm}, ensure_ascii=False))
        return 1 if noisy else 0
    wide = lambda s, w: s + " " * max(1, w - sum(2 if ord(c) > 0x2E7F else 1 for c in s))
    print(wide("写错的版本", 14) + "".join(wide(t, 10) for t in TOOLS) + "错在哪里")
    for bug, what, row, how in rows:
        print(wide(bug, 14) + "".join(wide("" if x is None else "抓住" if x else "·", 10) for x in row) + what + (f"（{how}）" if how else ""))
    print(f"对的版本 {len(good)} 个：" + (f"有误报 {noisy}" if noisy else "仿真和静态检查都没有报错")
          + "".join(f"；时序分析说 {t} 有 {v:.3f} ns 的违例，那条路径在两个没有关系的时钟之间，不该这样查" for t, v in alarm.items()))
    return 1 if noisy else 0


if __name__ == "__main__":
    sys.exit(main())
