#!/usr/bin/env python3
"""检查这一章的练习。平时通过 make ex-名字 或 tools/grade.py 使用：python3 judge.py 名字 ex|sol

    python3 judge.py slow ex --show     把 ex/slow.sv 和原来那一份的数字并排打印，不判分（make slow）
"""
from __future__ import annotations

import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "labs/mext"), str(ROOT / "tools")]
import brtrace  # noqa: E402
import predict  # noqa: E402
import rtl  # noqa: E402
import sysview  # noqa: E402
from env import tool_env  # noqa: E402

B = Path("build")
PC, LOOP = 0x8000_0100, 0x8000_0000


def fail(why: str) -> None:
    print(f"FAIL  {why}")
    sys.exit(1)


def answers(path: Path) -> dict[str, str]:
    """“名字 = 答案  # 注释” 一行一条"""
    rows = (line.split("#")[0].partition("=") for line in path.read_text(encoding="utf-8").splitlines())
    return {k.strip(): v.strip() for k, eq, v in rows if eq}


def tail(make, seq: str, warm: int = 40, rounds: int = 40) -> int:
    """把 seq 重复 warm + rounds 遍，只数后面 rounds 遍一共猜错几次"""
    p, wrong = make(), 0
    for i, t in enumerate(seq * (warm + rounds)):
        wrong += i >= warm * len(seq) and p.guess(PC, LOOP) != (t == "T")
        p.learn(PC, LOOP, t == "T")
    return wrong


def gshare(bits: int):
    return lambda: predict.gshare(1024, bits)


# ───────────────────────── 手算 ─────────────────────────
def hand(d: Path) -> str:
    got, bad = answers(d / "hand.txt"), []
    for name, value in got.items():
        kind, _, seq = name.partition("，")
        if kind == "历史位数":
            want = next(b for b in range(1, 9) if tail(gshare(b), seq) == 0)
        else:
            want = tail({"一位": predict.onebit, "两位": predict.twobit}[kind], seq) // 40
        if value != str(want):
            bad.append(name)
    if len(got) != 7:
        fail(f"应当有 7 行答案，现在有 {len(got)} 行：等号左边的不要改")
    if bad:
        fail(f"7 行里有 {len(bad)} 行不对：{'；'.join(bad)}")
    return "hand：7 个数都对"


# ───────────────────────── 骗过它 ─────────────────────────
def fool(d: Path) -> str:
    got, bad = answers(d / "fool.txt"), 0
    for k in "abc":
        seq = got.get(k, "")
        if not 1 <= len(seq) <= 24 or set(seq) - {"T", "N"}:
            fail(f"{k} 应当是 1 到 24 个 T 和 N")
        right = {n: 100 - 100 * tail(m, seq) / (40 * len(seq)) for n, m in (("一位", predict.onebit), ("两位", predict.twobit), ("gshare", gshare(8)))}
        ok = {"a": right["一位"] == 0 and right["两位"] == 0, "b": right["一位"] > right["两位"], "c": right["两位"] < 50 and right["gshare"] == 100}[k]
        bad += not ok
        print(f"{k} = {seq:<24}  猜对：" + "  ".join(f"{n} {v:.0f}%" for n, v in right.items()) + ("" if ok else "    不合要求"))
    if bad:
        fail(f"三串里有 {bad} 串不合要求")
    return "fool：三串都骗到了"


# ───────────────────────── gshare 的电路 ─────────────────────────
def gshare_rtl(d: Path) -> str:
    env, out = tool_env(), "build/judge_gshare.vvp"
    p = subprocess.run(["iverilog", "-g2012", "-Wall", "-Wno-timescale", "-s", "tb_dir", "-o", out, str(d / "gshare.sv"), "tb_dir.sv"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        fail(f"编译不过：\n{p.stdout}")
    bad = 0
    for name in ("fib", "sort", "dhrystone", "coremark"):
        want = predict.run(predict.gshare, brtrace.load(name)[1])
        said = subprocess.run(["vvp", "-n", out, f"+trace=build/{name}.br"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
        got = int(said.split("猜错")[1].split()[0]) if "猜错" in said else -1
        bad += got != want
        print(f"{name:<11} Python 猜错 {want:>6} 次，电路 {got:>6} 次{'' if got == want else '    不一样'}")
    if bad:
        fail(f"四个程序里有 {bad} 个对不上")
    return "gshare：四个程序都和 Python 一次不差"


# ───────────────────────── 两个都要 ─────────────────────────
def storage(obj, seen=None) -> int:
    """一个 Python 对象里一共记了多少位：表按最大的那个数算位宽，再乘项数；别的数按自己的位宽"""
    seen = set() if seen is None else seen
    if id(obj) in seen:
        return 0
    seen.add(id(obj))
    if isinstance(obj, (list, tuple)):
        if all(isinstance(v, int) for v in obj):
            return len(obj) * max((int(v).bit_length() for v in obj), default=0)
        return sum(storage(v, seen) for v in obj)
    if isinstance(obj, (dict, set, str, bytes)):
        fail("状态要放在列表和整数里：硬件里没有字典")
    if isinstance(obj, int):
        return int(obj).bit_length()
    return sum(storage(v, seen) for v in vars(obj).values()) if hasattr(obj, "__dict__") else 0


def mix(d: Path) -> str:
    kinds = predict.from_file(str(d / "mix.py"))
    if "mix" not in kinds:
        fail("文件里要有一个叫 mix 的类，带 guess 和 learn")
    total, bits = 0.0, 0
    print("MPKI          两位   gshare      mix")
    for name in brtrace.PROGRAMS:
        n, trace = brtrace.load(name)
        mine = kinds["mix"]()
        w = [predict.run(predict.twobit, trace), predict.run(predict.gshare, trace), predict.run(lambda: mine, trace)]
        bits = max(bits, storage(mine))
        total += 1000 * w[2] / n
        print(f"{name:<11}" + "".join(f"{1000 * v / n:>8.1f}" for v in w))
    mean = total / len(brtrace.PROGRAMS)
    print(f"平均 {mean:.2f}（不超过 14.5），用了 {bits} 位（不超过 8192）")
    if mean > 14.5 or bits > 8192:
        fail("还没有做到")
    return "mix：两边的好处都拿到了"


# ───────────────────────── 核里的预测器 ─────────────────────────
WHAT = [("分支", "branch_wrong"), ("返回", "ret_wrong"), ("别的跳转", "jump_wrong")]


def right(text: str, width: int) -> str:
    """靠右对齐：一个汉字占两格"""
    return " " * (width - sum(2 if ord(c) > 0x2e80 else 1 for c in text)) + text


def measure(conf: str, names: list[str], swap=None) -> dict[str, dict]:
    sysview.build(conf, B, monitor=False, fast=True, swap=swap)
    with ThreadPoolExecutor(3) as pool:
        return dict(zip(names, pool.map(lambda n: rtl.run(n, conf, swap), names)))


def slow(d: Path, show: bool = False) -> str:
    names, conf = ["matmul", "fib", "coremark"], rtl.config(3)
    good, mine = measure(conf, names), measure(conf, names, ("bpred", d / "slow.sv"))
    bad = 0
    print(right("猜错几次", 8) + "".join(right(w, 18) + " " for w, _ in WHAT).rstrip() + right("周期", 23))
    print(" " * 8 + (right("原来", 9) + right("这份", 9) + " ") * 3 + right("原来", 11) + right("这份", 11))
    for n in names:
        a, b = good[n], mine[n]
        off = [b[k] > a[k] * 1.02 + 5 for _, k in WHAT]
        bad += sum(off)
        print(f"{n:<8}" + "".join(f"{a[k]:>9,}{b[k]:>9,}{'*' if o else ' '}" for (_, k), o in zip(WHAT, off)) + f"{a['cycles']:>11,}{b['cycles']:>11,}")
    if show:
        return "带 * 的比原来多"
    if bad:
        fail(f"还有 {bad} 个数比原来多（带 * 的）")
    return "slow：三处都改对了，猜错的次数和原来一样"


def early(d: Path) -> str:
    conf, names = rtl.config(3, "BTB_ENTRIES=16"), ["coremark", "dhrystone", "fib", "interp"]
    good, mine = measure(conf, names), measure(conf, names, ("fetch", d / "early.sv"))
    print("            别的跳转猜错        返回猜错              周期")
    bad = []
    for n in names:
        a, b = good[n], mine[n]
        print(f"{n:<11}{a['jump_wrong']:>7,} → {b['jump_wrong']:>5,}{a['ret_wrong']:>9,} → {b['ret_wrong']:>5,}{a['cycles']:>12,} → {b['cycles']:>9,}（{100 * (b['cycles'] / a['cycles'] - 1):+.1f}%）")
        if b["ret_wrong"] > a["ret_wrong"] * 1.02 + 5:
            bad.append(f"{n} 的返回猜错得更多了：压栈了吗，栈顶恢复了吗")
        if n in ("coremark", "dhrystone") and b["jump_wrong"] > a["jump_wrong"] * 0.5:
            bad.append(f"{n} 里还有太多 jal 等到 M 段才改向")
        if b["cycles"] > a["cycles"] * 1.001:
            bad.append(f"{n} 变慢了")
    if bad:
        fail("；".join(bad))
    # 快了还不够，还得对：有 C 扩展、有 cache、有中断的那一种配置，跑 200 个随机程序，逐条和 ISS 对照
    sim = sysview.build("full,BPRED=3,BTB_ENTRIES=16", B, monitor=False, swap=("fetch", d / "early.sv"))
    p = subprocess.run([str(sim), "--random", "200"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        fail("四个程序都快了，随机程序却跑错了：\n" + p.stdout[-1500:])
    return "early：jal 在 D 段就改向，四个程序没有一个变慢，200 个随机程序全对"


def main() -> int:
    name, d = sys.argv[1], Path(sys.argv[2]).resolve()
    B.mkdir(exist_ok=True)
    if "--show" in sys.argv:
        print(slow(d, True))
        return 0
    checks = {"hand": hand, "fool": fool, "gshare": gshare_rtl, "slow": slow, "mix": mix, "early": early}
    print("PASS  " + checks[name](d))
    return 0


if __name__ == "__main__":
    sys.exit(main())
