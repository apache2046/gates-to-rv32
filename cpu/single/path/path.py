"""读 tb_path.sv 的输出，整理成“每条指令用到哪些线”的表（make path 调用）。

用法：python3 path/path.py build/path.out [--json]
作为模块：parse(文字) 返回每条指令的信号值、控制信号和试出来的“起不起作用”；网页上的数据通路部件用它。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
import rvsim  # noqa: E402

NETS = ["imm", "rs1_data", "rs2_data", "alu_a", "alu_b", "alu_y", "load_data", "wb_data", "pc_plus4"]


def parse(text: str) -> list[dict]:
    out = []
    for line in text.split("\n"):
        t = line.split()
        if not t or t[0] != "P":
            continue
        r: dict = {"used": {}, "halt": t[-1] == "halt"}
        for item in t[1:]:
            if "=" not in item:
                continue
            k, v = item.split("=")
            if ":" in v:
                v, u = v.split(":")
                r["used"][k] = u == "1"
            if "x" in v:                       # 从没写过的寄存器，值是未知的
                r[k] = None
            else:
                r[k] = int(v, 2) if k == "wstrb" else int(v, 10) if len(v) <= 2 else int(v, 16)
        r["asm"] = rvsim.disasm(r["insn"], r["pc"])
        out.append(r)
    return out


def main() -> None:
    rows = parse(Path(sys.argv[1]).read_text())
    if "--json" in sys.argv:
        print(json.dumps(rows))
        return
    short = {"rs1_data": "rs1", "rs2_data": "rs2", "load_data": "load", "wb_data": "wb", "pc_plus4": "pc+4"}
    print(f"{'':<20}" + "".join(f"{short.get(n, n):>8}" for n in NETS))
    for r in rows:
        if not r["halt"]:
            print(f"{r['asm']:<20}" + "".join(f"{'●' if r['used'][n] else '·':>8}" for n in NETS))
    print("● 改掉这根线上的值，这条指令的结果就变；· 随便怎么改都不影响")


if __name__ == "__main__":
    main()
