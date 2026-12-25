"""检查练习 trio（make ex-trio 调用）：python3 ex/judge_trio.py 放程序的目录

三颗神秘处理器，每颗两个小程序：x_fail.s 上它出错，x_ok.s 上它不出错，而两个程序只差一行。
能写出这样一对程序，就说明你知道它错在哪条指令、什么条件。
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verif"))
from shrink import Unusable, body, compare, golden, tool_env  # noqa: E402

LONGEST = 12


def check(k: str, folder: Path) -> str:
    """返回没通过的原因；通过就返回空串。"""
    vvp = f"build/tb_core_single_core_single_trio_{k}.vvp"
    p = subprocess.run(["make", "-s", vvp, f"DUT=trio/{k}/core_single.sv"], env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        sys.exit(p.stdout)
    lines = {}
    for name in (f"{k}_fail.s", f"{k}_ok.s"):
        lines[name] = [" ".join(t.split()) for t in body((folder / name).read_text(encoding="utf-8"))]
        if len(lines[name]) > LONGEST:
            return f"{name} 有 {len(lines[name])} 行，最多 {LONGEST} 行"
        try:
            words = golden(lines[name])
        except Unusable as e:
            return f"{name} 本身就不行：{e}"
        report = compare(words, vvp, name)
        if name.endswith("_ok.s") and report:
            return f"{name} 上它也出错了\n{report.rstrip()}"
        if name.endswith("_fail.s") and not report:
            return f"{name} 没有让它出错"
        if report:
            where = next(t for t in report.split("\n") if "处理器" in t)
    a, b = lines.values()
    differ = sum(x != y for x, y in zip(a, b)) + abs(len(a) - len(b))
    if differ != 1:
        return f"两个程序差了 {differ} 行，应该恰好差一行"
    print(f"对了    {k}：{where.strip()}")
    return ""


def main() -> None:
    folder, bad = Path(sys.argv[1]), 0
    for k in "abc":
        why = check(k, folder)
        if why:
            print(f"还不行  {k}：{why}")
            bad += 1
    if bad:
        sys.exit(f"FAIL  trio：还差 {bad} 颗")
    print("PASS  trio：三颗处理器的错误都说清楚了")


if __name__ == "__main__":
    main()
