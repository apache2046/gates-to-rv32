"""把“除以 d”换成“乘以 m，再右移 k 位”：对每个 k 找出 m，再把所有 n 位的 x 试一遍，看第一个算错的是谁。

    python3 magic.py 除数 位数        例如 python3 magic.py 10 8
"""
import sys

d, n = int(sys.argv[1]), int(sys.argv[2])
print(f"  x ÷ {d}，x 是 {n} 位（0 – {2**n - 1}）")
print("    k       m    第一个算错的 x")
k = d.bit_length()
while True:
    m = (2 ** k + d - 1) // d                       # 2^k / d，向上取整
    wrong = next((x for x in range(2 ** n) if x * m >> k != x // d), None)
    if wrong is None:
        print(f"   {k:2d}  {m:6d}    没有，全部正确")
        break
    print(f"   {k:2d}  {m:6d}    {wrong} × {m} >> {k} = {wrong * m >> k}，应当是 {wrong // d}")
    k += 1
