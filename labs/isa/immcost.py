"""立即数拼装电路要多大：把几种写法各综合一遍，报告晶体管数和查找表数。

    python3 immcost.py immgen.sv alt/immgen_straight.sv        加 --json 输出给画图脚本用的数据

晶体管  综合成 CMOS 的标准门，按每种门的管子数加起来（Yosys 的 stat -tech cmos），不算连线
查找表  映射到 iCE40 FPGA，用掉几个 4 输入查找表
扇出    指令的某一位最多接到几个门的输入上：接得越多，这根线越难推、越慢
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


def measure(path: str) -> dict:
    read = f"read_verilog -sv {path}; synth -top immgen -flatten; "
    cmos = yosys(read + "abc -g cmos; opt_clean; stat -tech cmos; write_json build/immcost.json")
    ice = yosys(f"read_verilog -sv {path}; synth_ice40 -top immgen; stat")
    mod = json.load(open("build/immcost.json", encoding="utf-8"))["modules"]["immgen"]
    load: dict = {}
    for cell in mod["cells"].values():
        for port, nets in cell["connections"].items():
            if cell["port_directions"][port] == "input":
                for n in nets:
                    load[n] = load.get(n, 0) + 1
    insn = mod["ports"]["insn"]["bits"]                         # insn[31:7]，第 0 项是第 7 位
    fan = {k + 7: load.get(n, 0) for k, n in enumerate(insn)}
    return {"file": path, "transistors": int(re.search(r"transistors.*?:\s*(\d+)", cmos).group(1)),
            "gates": int(re.findall(r"^\s*(\d+) cells$", cmos, re.M)[-1]),
            "lut": int(re.findall(r"^\s*(\d+)\s+SB_LUT4\s*$", ice, re.M)[-1]), "fanout": sum(fan.values()), "worst": max(fan.values())}


rows = [measure(a) for a in sys.argv[1:] if not a.startswith("--")]
if "--json" in sys.argv:
    print(json.dumps(rows))
else:
    print(f"  {'':<28}  晶体管    门  查找表  指令各位接出去的门输入")
    for r in rows:
        print(f"  {r['file']:<28}{r['transistors']:8d}{r['gates']:6d}{r['lut']:8d}{r['fanout']:14d}")
