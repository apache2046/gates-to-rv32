"""第 gdb 章的生成器：连不上的各种原因。每一行都由 soc/debug/fails.py 真的弄坏一次，屏幕上的话原样摘来。"""
import json
import re

from genlib import code, gen, run, table

# 名字：摘哪一句，怎么办
ROWS = {
    "nosim": (r"Failed to connect", "先开板子（<code>make board</code>），端口两边要一样"),
    "tdo0": (r"all zeroes", "量电源，量 <code>tdo</code>；确认芯片里装了调试模块（<code>HAS_JTAG=1</code>）"),
    "tdo1": (r"all ones", "查 <code>tdo</code> 有没有接错、短路"),
    "swap": (r"UNEXPECTED: 0x00000001", "<code>tms</code>、<code>tdi</code> 对调：状态机走不到该去的地方，IDCODE 不像样子"),
    "posedge": (r"idcode=0x20064002", "正好是应有的两倍，说明每一位都错开了一位：<code>tdo</code> 应当在下降沿变"),
    "irlen": (r"IR capture error", "<code>-irlen</code> 照芯片手册写；RISC-V 的 DTM 通常是 5"),
    "id": (r"expected 1 of 1", "线是通的，只是配置写的不是这颗芯片；上一行写着读到的是几"),
    "reset": (r"did not become active", "IDCODE 读得到，调试模块不回答：它还在复位里"),
    "noclk": (r"DMI operation didn't complete", "<code>tck</code> 那边是好的，<code>clk</code> 没有动：查晶振、PLL"),
    "nohalt": (r"unable to halt hart", "调试模块是好的，处理器不停：查 <code>haltreq</code> 有没有接到，总线有没有卡死"),
}


@gen("gdb_fails")
def gdb_fails(pg, pos, kw, cap):
    got = json.loads(run("python3 -B fails.py --json", "soc/debug", deps=["soc/sim/jtag.cpp", "cpu/sys/rtl"]).out)
    rows = []
    for item in got:
        rx, advice = ROWS[item["name"]]
        said = next((t for t in item["said"] if re.search(rx, t)), None)
        if said is None:
            raise RuntimeError(f"fails.py 的 {item['name']} 里找不到 {rx}：{item['said'][:3]}")
        said = re.sub(r" You could increase.*| \(mfg.*", "", re.sub(r"\s+", " ", said))
        rows.append([item["what"], code(said), advice])
    if len(rows) != len(ROWS):
        raise RuntimeError(f"应当有 {len(ROWS)} 种，得到 {len(rows)}")
    return table(["怎样弄坏的", "OpenOCD 说", "说明什么，查哪里"], rows)
