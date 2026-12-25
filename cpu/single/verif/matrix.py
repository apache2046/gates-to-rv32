"""七份改坏的处理器交给六道防线，每一格都是一次真实的运行（make matrix 调用）。

第一行是没有改动的处理器：哪道防线连它都不放过，就是误报。
用法：python3 verif/matrix.py [--json]
"""
import json
import re
import subprocess
import sys

BUGS = [
    ("", "没有改动"),
    ("lsu__lh", "lh 的符号位看错了一位"),
    ("core_single__bge", "bge 按无符号数比较"),
    ("decoder__srai", "srai 当成了 srli"),
    ("core_single__jalr", "jalr 的目标没有清最低位"),
    ("decoder__sltiu", "立即数运算也看第 30 位"),
    ("core_single__retx0", "写 x0 时退休口报错了数据"),
    ("decoder__far", "分支偏移的第 11 位取错了地方"),
]
NETS = [
    ("示例程序", "只比停机状态", ["run-all", "PLUS=+max=20000"]),
    ("官方测试", "只看自检", ["vsim-rvtests", "VSFLAGS=--free"]),
    ("官方测试", "逐条核对", ["vsim-rvtests"]),
    ("随机程序", "逐条核对", ["vsim-random", "N=20"]),
    ("加 --wide", "逐条核对", ["vsim-wide", "WIDE=20"]),
    ("形式验证", "对照规范", ["fv"]),
]


def judge(bug: str, args: list[str]) -> str:
    """空串：没有发现问题。否则是一句话的理由。"""
    p = subprocess.run(["make", "-s", *args] + ([f"BUG={bug}"] if bug else []), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    fails = [t for t in p.stdout.split("\n") if t.startswith("FAIL")]
    if p.returncode == 0 and "PASS" in p.stdout and not fails:
        return ""
    if m := re.search(r"\[run-(\w+)\]", p.stdout):                # 示例程序跑到第一个出错的就停下
        return m.group(1) + ("，不停机" if "超时" in p.stdout else "")
    if not fails or "没有得出结论" in p.stdout:                    # 不是查出了错误，是命令自己没有跑成
        sys.exit(f"make {' '.join(args)} BUG={bug} 没有跑成：\n{p.stdout[-1500:]}")
    if m := re.search(r"断言 (\w+)", fails[-1]):
        return m.group(1)
    if m := re.search(r"(\d+) 个程序里有 (\d+) 个", fails[-1]):
        return f"{m.group(2)} / {m.group(1)}"
    return re.match(r"FAIL\s+(\w+)", fails[0]).group(1)


def main() -> int:
    rows = [{"bug": bug, "what": what, "by": [judge(bug, args) for _, _, args in NETS]} for bug, what in BUGS]
    if "--json" in sys.argv:
        print(json.dumps({"nets": [n[:2] for n in NETS], "rows": rows}, ensure_ascii=False))
    else:
        for r in rows:
            print("".join(f"{x or '·':>14}" for x in r["by"]) + f"   {r['what']}")
        print("（每一格写着在哪个程序、几个程序或哪条断言上发现；· 是没有发现。六列依次是："
              + "、".join(f"{a}{b}" for a, b, _ in NETS) + "）")
    if any(rows[0]["by"]):
        print("FAIL  matrix：没有改动的处理器也被判为有错")
        return 1
    if missed := [r["what"] for r in rows[1:] if not any(r["by"])]:
        print(f"FAIL  matrix：谁也没有抓住：{'、'.join(missed)}")
        return 1
    if "--json" not in sys.argv:
        print("PASS  matrix：正确的处理器六道都通过，七处错误每一处至少有一道抓得住")
    return 0


if __name__ == "__main__":
    sys.exit(main())
