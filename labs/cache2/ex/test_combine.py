#!/usr/bin/env python3
"""检查会合并的写缓冲；加上轨迹文件，就在真实程序上数一数：test_combine.py 答案.py [轨迹 …]"""
import importlib.util
import random
import sys
from pathlib import Path

path = Path(sys.argv[1])
spec = importlib.util.spec_from_file_location("answer", path)
answer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(answer)

if len(sys.argv) == 2:
    def want(addrs, line, depth):               # 另一种写法：记住每一行是第几个进来的
        order, sent, n = {}, 0, 0
        for a in addrs:
            if a // line not in order:
                if len(order) == depth:
                    del order[min(order, key=order.get)]
                    sent += 1
                n += 1
                order[a // line] = n
        return sent + len(order)
    rng = random.Random(1)
    for i in range(500):
        line, depth = rng.choice((8, 16, 32)), rng.randint(1, 8)
        addrs = [rng.randrange(0, 16 * line, 4) for _ in range(rng.randint(0, 40))]
        got = answer.requests(addrs, line, depth)
        if got != want(addrs, line, depth):
            print(f"FAIL  combine：每行 {line} 字节、{depth} 项，依次写 {' '.join(f'{a:x}' for a in addrs)}\n      你数出 {got} 次，应当是 {want(addrs, line, depth)} 次")
            sys.exit(1)
    print("PASS  combine：500 串随机的 store 都和参考模型一致")
for name in sys.argv[2:]:
    stores = [int(t[2:10], 16) for t in open(name) if t[0] == "w"]
    counts = [answer.requests(stores, 16, d) for d in (1, 2, 4, 8)]
    print(f"{Path(name).stem:<12} store {len(stores):>6} 个；合并以后，1、2、4、8 项的缓冲各送 " + "、".join(f"{c}" for c in counts) + " 次")
