"""把 tb_path.sv 的输出整理成“每条指令每个周期做了什么”（make path 调用）。

用法：python3 path/path.py build/path.out [--json]
作为模块：parse(文字) 返回一条一条的指令，每条里是它经过的各个周期；网页上的部件、微操作表和练习 table 都用它。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
import rvsim  # noqa: E402

STATE = ["FETCH", "DECODE", "EXEC", "MEM", "BRANCH"]
OPS = {0: "+", 8: "-", 1: "<<", 2: "< 有符号", 3: "< 无符号", 4: "^", 5: ">>", 13: ">>>", 6: "|", 7: "&"}
# 微操作：练习里的写法 → 打印时的样子
NAMES = {"ir=mem": "ir ← mem[pc]", "a=rs1": "a ← rs1", "a=alu": "a ← ALU", "pc=alu": "pc ← ALU", "rd=alu": "rd ← ALU",
         "rd=mem": "rd ← mem[a]", "take=cmp": "take ← 比较", "mem=rs2": "mem[a] ← rs2"}


def parse(text: str) -> list[dict]:
    """返回 [{pc, insn, asm, cycles: [每个周期的信号]}]。"""
    out: list[dict] = []
    for line in text.split("\n"):
        t = line.split()
        if not t or t[0] != "M":
            continue
        r: dict = {"used": {}}
        for item in t[1:]:
            k, v = item.split("=")
            if ":" in v:
                v, u = v.split(":")
                r["used"][k] = u == "1"
            r[k] = None if "x" in v else int(v, 2) if k == "wstrb" else int(v, 10) if len(v) <= 2 else int(v, 16)
        r["state"] = STATE[r["state"]]
        if r["state"] == "FETCH" and (not out or out[-1]["cycles"][-1]["done"]):
            out.append({"pc": r["pc"], "insn": r["rdata"], "cycles": []})
        out[-1]["cycles"].append(r)
    for i in out:
        i["asm"] = rvsim.disasm(i["insn"], i["pc"])
    return out


def ops(r: dict) -> list[tuple[str, str]]:
    """这个周期结束时谁更新了：[(练习里的写法, 打印时的样子)]。"""
    keys = [("ir=mem", r["w_ir"]), ("a=rs1", r["w_a"] and r["state"] == "DECODE"), ("a=alu", r["w_a"] and r["state"] == "EXEC"),
            ("take=cmp", r["w_take"]), ("rd=alu", r["w_rd"] and r["state"] != "MEM"), ("rd=mem", r["w_rd"] and r["state"] == "MEM"),
            ("pc=alu", r["w_pc"]), ("mem=rs2", r["wstrb"])]
    return [(k, NAMES[k]) for k, on in keys if on]


def alu(r: dict) -> str:
    """这个周期 ALU 算了什么；结果没有人要的时候返回空串。"""
    return f"{r['alu_a']:x} {OPS[r['alu_op']]} {r['alu_b']:x} = {r['alu_y']:x}" if r["used"]["alu_y"] else ""


def main() -> None:
    items = parse(Path(sys.argv[1]).read_text())
    if "--json" in sys.argv:
        print(json.dumps(items))
        return
    print(f"{'':<20}{'状态':<6}{'ALU 算什么':<25}这个周期结束时更新")
    for i in items:
        for n, c in enumerate(i["cycles"]):
            job = alu(c)
            wide = sum(1 for ch in job if ord(ch) > 0x2e80)
            print(f"{i['asm'] if n == 0 else '':<20}{c['state']:<8}{job:<{28 - wide}}{'，'.join(s for _, s in ops(c))}")


if __name__ == "__main__":
    main()
