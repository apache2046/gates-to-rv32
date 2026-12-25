"""练习 order 的裁判：运行 order/ 里的三段程序，和你写的次序比。

    python3 -B judge_order.py ex/order.txt
"""
import re
import sys

from lab import icarus, run

mine = dict(re.findall(r"^([123]):[ \t]*(.*?)[ \t]*$", open(sys.argv[1], encoding="utf-8").read(), re.M))
bad = 0
for k in "123":
    real = run(icarus(f"p{k}", [f"order/p{k}.sv"], f"build/order{k}.vvp"))[1].split()
    guess = mine.get(k, "").replace("，", " ").replace(",", " ").split()
    if guess == real:
        print(f"  ✓ 第 {k} 段：{' '.join(real)}")
        continue
    bad += 1
    if not guess:
        print(f"  ✗ 第 {k} 段：还没有写")
    elif len(guess) != len(real):
        print(f"  ✗ 第 {k} 段：一共会打印 {len(real)} 个数，你写了 {len(guess)} 个")
    else:
        first = next(i for i in range(len(real)) if guess[i] != real[i])
        print(f"  ✗ 第 {k} 段：第 {first + 1} 个数不对")
if bad:
    print(f"FAIL  order：还有 {bad} 段没有预判对。改之前先说清楚：那一行在哪个区执行，那时写入生效了没有")
    sys.exit(1)
print("PASS  order：三段都预判对了")
