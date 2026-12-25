#!/usr/bin/env python3
"""核对练习 review：python3 review.py ex/review.txt。答案按代码里的文字去找行号，不写死。"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
code = (HERE / "ex/review.sv").read_text(encoding="utf-8").splitlines()

# 每一处：认哪些行（代码里的文字），一句话
SPOTS = [
    ([r"^`define FULL"], "宏"),
    ([r"parameter int N_FAN", r"logic \[7:0\]  duty0, duty1"], "假的参数"),
    ([r"parameter int SEL_W"], "推算出来的量写成了 parameter"),
    ([r"lint_off"], "关掉警告不写理由"),
    ([r"sync2 u_sync"], "按次序接线"),
    ([r"else if \(duty0 != 8'd0\)", r"if \(hot_s\) want0", r"^    always_comb begin"], "锁存器"),
    ([r"assign want1"], "复制粘贴忘了改"),
    ([r"pwm_cnt = rst"], "时钟沿上用了 ="),
    ([r"// always_ff"], "注释掉的旧代码"),
    ([r"24_999_999"], "魔数"),
]
where = [{i + 1 for i, t in enumerate(code) for p in pats if re.search(p, t)} for pats, _ in SPOTS]

said = []
for t in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    m = re.match(r"\s*(\d+)", t)
    if m:
        said.append(int(m.group(1)))
if len(said) > 16:
    sys.exit(f"FAIL  review：写了 {len(said)} 行，最多 16 行。挑你最有把握的")

found = set()
for n in said:
    hit = [k for k, lines in enumerate(where) if n in lines]
    if hit:
        found.add(hit[0])
        print(f"  第 {n:2} 行  找对了：{SPOTS[hit[0]][1]}")
    else:
        print(f"  第 {n:2} 行  没有算在这十处里。也许你说得也对，交上来之后对照解答看看")
left = [min(where[k]) for k in range(len(SPOTS)) if k not in found]
if left:
    parts = [(a, sum(1 for x in left if a <= x < a + 20)) for a in range(1, len(code) + 1, 20)]
    print("  还没找到的：" + "，".join(f"第 {a} – {min(a + 19, len(code))} 行里 {c} 处" for a, c in parts if c))
    print(f"FAIL  review：10 处里找到了 {len(found)} 处")
    sys.exit(1)
print("PASS  review：10 处全找到了")
