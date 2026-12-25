"""整个系统的网表里，每一部分用了多少：按单元名字的前缀分组（展平以后，名字里还留着原来的层次）。

    python3 parts.py build/soc.json            表格
    python3 parts.py build/soc.json --json     给网页画图用

“查找表”数的是要占掉芯片上多少个查找表的位置：LUT4 占 1 个，CCU2C（两位进位）占 2 个，TRELLIS_DPR16X4（16 × 4 的小 RAM）占 6 个。
"""
import json
import sys
from collections import Counter
from pathlib import Path

COST = {"LUT4": ("lut", 1), "CCU2C": ("lut", 2), "TRELLIS_DPR16X4": ("lut", 6), "TRELLIS_FF": ("ff", 1), "DP16KD": ("bram", 1), "MULT18X18D": ("dsp", 1),
        "SB_LUT4": ("lut", 1), "SB_RAM40_4K": ("bram", 1), "SB_MAC16": ("dsp", 1), "SB_DFF": ("ff", 1)}
# 从上往下，第一个对得上的前缀说了算
PARTS = [("取指：I-cache、分支预测、队列", "u_soc.u_core.u_fetch"), ("装入写出：D-cache", "u_soc.u_core.u_lsu"), ("控制寄存器与异常", "u_soc.u_core.u_csr"), ("乘除法", "u_soc.u_core.g_muldiv"),
         ("寄存器堆", "u_soc.u_core.u_regs"), ("流水线的其余部分", "u_soc.u_core"), ("RAM", "u_soc.u_ram"), ("总线", ("u_soc.g_two", "u_soc.u_bridge", "u_soc.u_xbar")), ("串口", "u_soc.u_uart"),
         ("中断：CLINT、PLIC", ("u_soc.u_clint", "u_soc.u_plic")), ("GPIO、关机口、上电复位", "")]


def parts(path: str) -> list[dict]:
    mods = json.loads(Path(path).read_text(encoding="utf-8"))["modules"].values()
    top = next(m for m in mods if "top" in m["attributes"])
    out = [{"name": n, "use": Counter()} for n, _ in PARTS]
    for name, cell in top["cells"].items():
        kind = "SB_DFF" if cell["type"].startswith("SB_DFF") else cell["type"]
        if kind in COST:
            col, n = COST[kind]
            at = next(i for i, (_, p) in enumerate(PARTS) if name.startswith(p))
            out[at]["use"][col] += n
    return out


def pad(s: str, n: int) -> str:
    return s + " " * max(1, n - sum(2 if ord(c) > 0x2e80 else 1 for c in s))


if __name__ == "__main__":
    p = parts(sys.argv[1])
    if "--json" in sys.argv:
        print(json.dumps(p, ensure_ascii=False))
    else:
        print(pad("", 30) + "查找表  触发器  块RAM  乘法器")
        for r in p + [{"name": "合计", "use": sum((r["use"] for r in p), Counter())}]:
            u = r["use"]
            print(pad(r["name"], 30) + f"{u['lut']:6d}{u['ff']:8d}{u['bram'] or '':>7}{u['dsp'] or '':>8}")
