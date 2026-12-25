#!/usr/bin/env python3
"""检查练习 tagbits：正确的 cache 必须放行；tag 比较少看任何一位的 22 个版本，每个都要被抓住。

    python3 judge_tagbits.py ex/tagbits.sv build

22 个版本不必各编译一次：往 icache_dm 的比较器里加一个掩码，掩码为 1 的那一位不参加比较，运行时再指定是哪一位。
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from env import tool_env  # noqa: E402

GOOD = "tag_q == a_tag"
TAG_BITS = 22


def run(cmd: list[str]) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=HERE, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return p.returncode, p.stdout


def main() -> int:
    mine, out = sys.argv[1], HERE / sys.argv[2]
    text = (HERE / "icache_dm.sv").read_text(encoding="utf-8")
    assert text.count(GOOD) == 1 and text.count("    typedef enum") == 1
    text = text.replace(GOOD, "(tag_q | mask) == (a_tag | mask)").replace(
        "    typedef enum", "    logic [TW-1:0] mask;\n    initial if (!$value$plusargs(\"mask=%h\", mask)) mask = '0;\n    typedef enum")
    (out / "tagbits_dut.sv").write_text(text, encoding="utf-8")
    vvp = str(out / "tagbits.vvp")
    rc, log = run(["iverilog", "-g2012", "-s", "tb_tagbits", "-o", vvp, mine, str(out / "tagbits_dut.sv"), "ex/tb_tagbits.sv"])
    if rc:
        print(log)
        print("FAIL  编译不过")
        return 1
    rc, log = run(["vvp", "-n", vvp])
    if rc:
        print(log, end="")
        print("FAIL  正确的 cache 也没有通过：先看上面这一条")
        return 1
    escaped = [k for k in range(TAG_BITS) if run(["vvp", "-n", vvp, f"+mask={1 << k:x}"])[0] == 0]
    if escaped:
        print(f"FAIL  tag 的这些位少比了，你的地址没有测出来：{' '.join(map(str, escaped))}（第 0 位是最低位）")
        return 1
    print(f"PASS  tagbits：正确的 cache 放行，少比任何一位的 {TAG_BITS} 个版本都抓住了")
    return 0


if __name__ == "__main__":
    sys.exit(main())
