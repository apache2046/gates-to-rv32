"""检查 p_value：手算得出来的几组，再和 pnr/ab.py 比几组随机的。

    python3 ex/tb_perm.py ex/perm.py
"""
import importlib.util
import random
import sys

sys.path.insert(0, "pnr")
import ab  # noqa: E402

spec = importlib.util.spec_from_file_location("perm", sys.argv[1])
perm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(perm)
CASES = [([1, 2, 3], [11, 12, 13], 2 / 20, "三对三，完全分开：20 种分法里只有 2 种这么极端"), ([1, 2, 3, 4], [11, 12, 13, 14], 2 / 70, "四对四，完全分开"),
         ([5, 5, 5], [5, 5, 5], 1.0, "全都一样"), ([1.0], [2.0, 3.0], 2 / 3, "一对二：三种分法里有两种差得至少这么多")]
rng = random.Random(4)
for _ in range(6):
    x, y = [round(rng.gauss(100, 4), 1) for _ in range(5)], [round(rng.gauss(103, 4), 1) for _ in range(6)]
    CASES.append((x, y, ab.permutation(x, y), "随机的五对六"))
bad = 0
for a, b, want, what in CASES:
    got = perm.p_value(list(a), list(b))
    if abs(got - want) > 1e-6:
        bad += 1
        print(f"不对：{what}，应当是 {want:.4f}，你的是 {got:.4f}")
print(f"FAIL  {len(CASES)} 组里错了 {bad} 组" if bad else f"PASS  {len(CASES)} 组全对")
sys.exit(1 if bad else 0)
