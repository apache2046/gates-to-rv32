"""量一量同一个电路的几种写法各有多大、多深。Makefile 里的 make area-… 调用它。

    python3 area.py 模块:文件,文件[:参数=值,参数=值] …      每个参数是一份写法
    python3 area.py --parts 模块:文件,文件                   不展平，逐个子模块报告（看面积花在哪一部分）
    加 --json 则输出给画图脚本用的数据；加 --quick 只算晶体管和级数（大电路映射成查找表要好几分钟）
    加 --raw 不让综合器合并连在一起的加法，看代码本来的结构；同样只算这两列
    加 --gates 只数门和级数，不换算成晶体管（32 位的除法器换算一次要好几分钟）

晶体管  综合成 CMOS 的标准门（与非、或非、异或、选择器……），按每种门的管子数加起来，不算连线。Yosys 的 stat -tech cmos
级数    不让优化器重排，最长的一条路要穿过几个门（和 make depth-… 一样）
iCE40   映射到这款 FPGA，用掉几个 4 输入查找表；“进位”是专用进位单元的个数
ECP5    映射到另一款 FPGA，用掉几个 4 输入查找表；用到了片上现成的乘法器时，多一列 DSP 数它们的个数
"""
import json
import re
import subprocess
import sys


def yosys(script: str) -> str:
    r = subprocess.run(["yosys", "-p", script], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode:
        sys.exit(r.stdout[-1500:])
    return r.stdout


def last_stat(text: str) -> str:
    return text[text.rindex("Printing statistics"):]


def count(text: str, cell: str) -> int:
    m = re.search(rf"^\s*(\d+)\s+{cell}\s*$", text, re.M)
    return int(m.group(1)) if m else 0


def split(arg: str) -> tuple:
    top, files, params = (arg.split(":") + [""])[:3]
    return top, files.replace(",", " "), [p.split("=") for p in params.split(",") if p]


def measure(arg: str) -> dict:
    top, files, params = split(arg)
    read = f"read_verilog -sv {files}; " + "".join(f"chparam -set {k} {v} {top}; " for k, v in params)
    raw = "-noalumacc" if RAW else ""
    cmos = "" if GATES else last_stat(yosys(f"{read} synth -top {top} -flatten {raw}; abc -g cmos; opt_clean; stat -tech cmos"))
    deep = yosys(f"{read} synth -top {top} -flatten {raw} -noabc; ltp -noff; stat")
    ice = "" if QUICK else last_stat(yosys(f"{read} synth_ice40 -top {top} -flatten; stat"))
    ecp = "" if QUICK else last_stat(yosys(f"{read} synth_ecp5 -top {top}; stat"))
    return {"top": top, "file": files.split()[-1], "params": {k: int(v) for k, v in params},
            "transistors": 0 if GATES else int(re.search(r"transistors.*?:\s*(\d+)", cmos).group(1)), "gates": count(last_stat(deep), "cells"),
            "depth": int(re.search(r"length=(\d+)", deep).group(1)), "lut": count(ice, "SB_LUT4"), "carry": count(ice, "SB_CARRY"),
            "ecp5": count(ecp, "LUT4"), "dsp": count(ecp, "MULT18X18D")}


def parts(arg: str) -> list:
    """每个子模块单独综合，再数它自己的晶体管。"""
    top, files, _ = split(arg)
    text = last_stat(yosys(f"read_verilog -sv {files}; synth -top {top}; abc -g cmos; opt_clean; stat -tech cmos"))
    out = []
    for name, body in re.findall(r"^=== (\w+) ===$(.*?)(?=^===|\Z)", text, re.M | re.S):
        m = re.search(r"transistors.*?:\s*(\d+)", body)
        if name.startswith("part_") and m:
            out.append({"part": name, "transistors": int(m.group(1)), "gates": count(body, "cells")})
    return sorted(out, key=lambda r: -r["transistors"])


def pad(s: str, w: int, left: bool = False) -> str:
    gap = " " * (w - sum(2 if ord(c) > 0x2e80 else 1 for c in s))
    return gap + s if left else s + gap


def names_of(rows: list) -> list:
    """表格第一列写什么：模块不同写模块名，文件不同写文件名；参数是开关就写开了哪些，参数是数就写出它的值。"""
    values = [tuple(r["params"].items()) for r in rows]
    if len({r["top"] for r in rows}) == 1 and any(values) and all(v in (0, 1) for vs in values for _, v in vs):
        return ["+ " + " ".join(k for k, v in vs if v) if any(v for _, v in vs) else "不加" for vs in values]
    base = [r["file"] if len({x["file"] for x in rows if x["top"] == r["top"]}) > 1 else r["top"] for r in rows]
    return [b + ("" if len(set(values)) == 1 else "  " + "、".join(f"{k} = {v}" for k, v in vs)) for b, vs in zip(base, values)]


args = [a for a in sys.argv[1:] if not a.startswith("--")]
RAW, GATES = "--raw" in sys.argv, "--gates" in sys.argv
QUICK = RAW or GATES or "--quick" in sys.argv
if "--parts" in sys.argv:
    rows = parts(args[0])
    total = sum(r["transistors"] for r in rows)
    if "--json" not in sys.argv:
        for r in rows:
            print(f"  {pad(r['part'], 14)}{r['transistors']:6d} 个晶体管  {100 * r['transistors'] / total:5.1f}%")
        print(f"  {pad('合计', 14)}{total:6d}")
else:
    rows = [measure(a) for a in args]
    if "--json" not in sys.argv:
        names = names_of(rows)
        w = max(6, *(len(n) for n in names)) + 2
        cols = [("门", "gates") if GATES else ("晶体管", "transistors"), ("级数", "depth")]
        cols += [] if QUICK else [("iCE40", "lut"), ("（进位）", "carry"), ("ECP5", "ecp5")]
        cols += [("DSP", "dsp")] if any(r["dsp"] for r in rows) else []
        print("  " + pad("写法", w) + "".join(pad(h, 9, True) for h, _ in cols))
        for n, r in zip(names, rows):
            print("  " + pad(n, w) + "".join(f"{r[k]:9d}" for _, k in cols))
if "--json" in sys.argv:
    print(json.dumps(rows))
