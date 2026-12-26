"""把 KiCad 说的话记下来，没有 KiCad 的人也看得到：结果写在 data/erc.txt，书里印的就是它。要用 KiCad 10，大约一分钟。

    python3 record.py           重新记一遍
    python3 record.py --check   只比较，看 data/erc.txt 是不是还对
"""
import os
import re
import subprocess
import sys

from net import HERE

CASES = (("make draw", "照着描述画", ""), ("make draw BUG=flag", "没有放电源旗子", "flag"), ("make draw BUG=typo", "把一处 RST_N 写成了 RSTN", "typo"),
         ("make draw BUG=lamp", "灯画反了", "lamp"), ("make draw BUG=pull", "忘了上拉电阻", "pull"))
SWAPS = (("U2.2 U2.5", "整块 G1，flash 的两根数据线接反"), ("U3.2 U3.5", "整块 G1，PSRAM 的两根数据线接反"), ("R22.1 R23.1", "整块 G1，红色的高低两位接反"))


def run(cmd, cwd, **env):
    p = subprocess.run([sys.executable, "-B", *cmd], cwd=cwd, env={**os.environ, **env}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = p.stdout.decode("utf-8")
    if "ERC" not in text:
        raise SystemExit(text or "KiCad 没有运行起来")
    return text


def record():
    out = []
    for cmd, why, bug in CASES:
        text = run(["sch.py", "../sch/reset/reset.py"], HERE.parent / "flow", BUG=bug)
        said = [re.sub(r"^\s*ERC：(\w+) (\w+)：(.*)｜(.*)$", r"    \1  \4\n        \3", t) for t in text.splitlines() if t.strip().startswith("ERC：")]
        out += [f"$ {cmd}    # {why}", *said, f"    ERC：{len(said)} 处问题", ""]
    for pins, why in SWAPS:
        text = run(["erc.py", *pins.split()], HERE).replace("KiCad 导出的网表里，", "")
        text = re.sub(r"ERC 看了 \d+ 个器件", "ERC", text)                                  # 板子还会改，个数不记
        out += [f"$ make erc SWAP=\"{pins}\"    # {why}", *("    " + t for t in text.strip().splitlines()), ""]
    run(["sch.py", "../sch/reset/reset.py"], HERE.parent / "flow", BUG="")                  # 最后留下一张对的图
    return "\n".join(out).strip() + "\n"


if __name__ == "__main__":
    new, f = record(), HERE / "data" / "erc.txt"
    if "--check" in sys.argv:
        same = f.exists() and f.read_text(encoding="utf-8") == new
        print("PASS  data/erc.txt 和 KiCad 现在说的一样" if same else f"FAIL  不一样了：\n{new}")
        sys.exit(0 if same else 1)
    f.write_text(new, encoding="utf-8")
    print(new)
