"""用你的模拟器跑一遍 41 个官方测试。

    python3 official.py                               ex/ 里你写的
    python3 official.py --from sol                    参考答案
    python3 official.py --swap bugs/step3_jalr.py     参考答案里换上一个有错的版本
"""
import sys
from pathlib import Path

from check import HERE, Build, SimError, Todo, official_tests, rvsim

args = sys.argv[1:]
swap = args[args.index("--swap") + 1] if "--swap" in args else ""
folder = "sol" if swap else args[args.index("--from") + 1] if "--from" in args else "ex"
m = Build(HERE / folder, swap={int(Path(swap).name[4]): Path(swap)} if swap else None).m
good, bad = [], []
for f in official_tests():
    try:
        n = m.run_test(rvsim.read_hex(f))
        (bad if n else good).append(f.stem if not n else f"{f.stem}（第 {n} 小项）" if n > 0 else f"{f.stem}（没有结论）")
    except SimError as e:
        bad.append(f"{f.stem}（{e}）")
    except Todo as e:
        sys.exit(f"{e} 还没有写：先做完六步，或者加上 SOL=1")
for k in range(0, len(good), 14):
    print("  ✓ " + " ".join(good[k:k + 14]))
for t in bad:
    print("  ✗ " + t)
print(f"{'FAIL' if bad else 'PASS'}  官方测试：{len(good)} 个通过，{len(bad)} 个没过")
sys.exit(bool(bad))
