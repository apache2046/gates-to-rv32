#!/usr/bin/env python3
"""【先别看】由正确的设计 golden/ptimer.sv 生成 12 个错误版本 bugs/01.sv … 12.sv，每个只有一处错。

    python3 -B golden/make_bugs.py            重新生成
    python3 -B golden/make_bugs.py --check    只核对：bugs/ 里的文件和现在会生成的是不是一样；
                                              两份正确的设计内部是不是真的没有同名的信号（偷看内部的测试台靠这一点露馅）

错误版本里去掉了全部注释，免得注释泄露答案。
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "bugs"

# (编号, 种类, 违反哪一条, 错在哪里, [(原文, 改成), …])
BUGS = [
    ("01", "接线", "S16", "LOST 的中断接到了 GOT 的使能位上",
     [("assign irq = |(flag & ie);",
       "assign irq = (flag[0] && ie[0]) || ((flag[1] || flag[2]) && ie[1]);")]),
    ("02", "边界", "S11", "PWM 多亮一格：小于写成了小于等于",
     [("assign pwm = en && (count < cmp_a);", "assign pwm = en && (count <= cmp_a);")]),
    ("03", "罕见组合", "S6", "判断数到头用了等于：停下来把 PERIOD 改到 COUNT 以下再启动，就再也碰不上了",
     [("assign wrap = tick && (count >= period_a);", "assign wrap = tick && (count == period_a);")]),
    ("04", "复位", "S1", "CAPT 没有复位，上电时靠的是 FPGA 式的初值",
     [("    always_ff @(posedge clk) begin\n        if (rst) begin\n            cap_q <= 1'b0;\n            capt  <= 16'd0;\n            flag  <= 3'd0;\n",
       "    initial begin\n        cap_q = 1'b0;\n        capt  = 16'd0;\n        flag  = 3'd0;\n    end\n\n"
       "    always @(posedge clk) begin\n        if (rst) begin\n            cap_q <= 1'b0;\n            flag  <= 3'd0;\n")]),
    ("05", "同时发生", "S15", "标志在同一拍又置又清时，清除占了上风",
     [("flag <= (flag & ~clr) | set;", "flag <= (flag | set) & ~clr;")]),
    ("06", "长时间", "S6", "计数器分成两段来加，低 12 位的进位没有送到高 4 位",
     [("else if (tick)   count <= count + 16'd1;", "else if (tick)   count <= {count[15:12], count[11:0] + 12'd1};")]),
    ("07", "边界", "S5", "预分频差一拍：数了 PRESC 个周期，不是 PRESC + 1 个",
     [("assign tick = en && (pre == presc_a);", "assign tick = en && (pre + 8'd1 >= presc_a);")]),
    ("08", "优先级", "S8", "单次结束和软件写 CTRL 撞在一起时，硬件占了上风",
     [("            en  <= wdata[0];\n", "            en  <= wdata[0] && !(wrap && one);\n")]),
    ("09", "位宽与符号", "S11", "PWM 的比较器把两个数当成了有符号数",
     [("assign pwm = en && (count < cmp_a);", "assign pwm = en && ($signed(count) < $signed(cmp_a));")]),
    ("10", "译码", "S3", "写译码只看了地址的低两位，写 4 – 7 号会改到 0 – 3 号",
     [("(addr == 3'd0)", "(addr[1:0] == 2'd0)"), ("(addr == 3'd1)", "(addr[1:0] == 2'd1)"),
      ("(addr == 3'd2)", "(addr[1:0] == 2'd2)"), ("(addr == 3'd3)", "(addr[1:0] == 2'd3)")]),
    ("11", "同时发生", "S10", "回零那一拍写进来的 CMP，晚了整整一个周期才生效",
     [("cmp_a    <= cmp_n;", "cmp_a    <= cmp;")]),
    ("12", "保持", "S13", "GOT 还没清又来一次捕获时，CAPT 被盖掉了",
     [("if (rise && !held) capt <= count;", "if (rise) capt <= count;")]),
]


def strip_comments(text: str) -> str:
    out = []
    for line in text.split("\n"):
        code = re.sub(r"\s*//.*$", "", line)
        if code or not line.strip():                # 整行注释删掉，原来的空行留着
            out.append(code)
    return "\n".join(out).strip("\n") + "\n"


def build() -> dict[str, str]:
    base = strip_comments((HERE / "ptimer.sv").read_text(encoding="utf-8"))
    files = {}
    for no, _, _, _, edits in BUGS:
        text = base
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"{no}：要替换的文字出现了 {text.count(old)} 次，应当恰好 1 次：{old.strip()}")
            text = text.replace(old, new)
        files[f"{no}.sv"] = f"// ptimer，第 {no} 号版本。和规格书至少有一处不符。\n" + text
    return files


def inside(name: str) -> set[str]:
    """golden/ 里一份设计内部声明的信号名，端口不算。"""
    body = strip_comments((HERE / name).read_text(encoding="utf-8")).split("\n);\n", 1)[1]
    found = re.findall(r"^\s*logic\s*(?:\[[^\]]*\]\s*)?([\w,\s]+);", body, re.M)
    return {n.strip() for names in found for n in names.split(",")}


def main() -> int:
    files = build()
    if "--check" in sys.argv:
        bad = [n for n, t in files.items() if not (OUT / n).exists() or (OUT / n).read_text(encoding="utf-8") != t]
        print(f"FAIL  和 golden/ptimer.sv 对不上：{' '.join(bad)}" if bad else f"PASS  {len(files)} 个错误版本和 golden/ptimer.sv 对得上")
        a, b = inside("ptimer.sv"), inside("ptimer_b.sv")
        print(f"FAIL  两份正确的设计内部有同名的信号：{' '.join(sorted(a & b))}" if a & b else f"PASS  两份正确的设计内部各有 {len(a)} 个和 {len(b)} 个信号，没有一个同名")
        return 1 if bad or a & b else 0
    OUT.mkdir(exist_ok=True)
    for name, text in files.items():
        (OUT / name).write_text(text, encoding="utf-8")
    print(f"写了 {len(files)} 个文件到 bugs/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
