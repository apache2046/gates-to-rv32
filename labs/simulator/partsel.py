"""用 minisim 重演一个真实的仿真器 bug：always_comb 读了信号的一段，该重算的时候却没有被叫醒。

被仿真的电路，y 应当永远等于 a + b：
    assign b   = src;                    b 比 a 晚一步才变
    assign sum = a + b;
    always_comb y = sum[7:0];

编译器给 sum[7:0] 单独造了一个小节点 part。块只盯着 part，跑起来读的却是整个 sum。

    python3 -B partsel.py
"""
import random

from minisim import Sim, change


def simulate(seed, watch_part):
    """随机换 50 组输入，返回算错的那几次。watch_part=True 就是有 bug 的那种盯法。"""
    sim, rnd = Sim(seed), random.Random(seed)
    a, src, b = sim.signal("a", 8, 5), sim.signal("src", 8, 3), sim.signal("b", 8, 3)
    total, part, y = sim.signal("sum", 9, 8), sim.signal("part", 8, 8), sim.signal("y", 8, 8)
    wrong = []

    @sim.comb
    def wire(): b.set(src.val)

    @sim.comb
    def adder(): total.set(a.val + b.val)

    @sim.comb
    def slicer(): part.set(total.val)

    @sim.always(change(a) + change(part if watch_part else total))
    def block(): y.set(total.val)

    @sim.initial
    def stimulus():
        for _ in range(50):
            yield 5
            want = a.val + b.val if rnd.random() < 0.5 else rnd.randrange(10, 60)      # 一半的时候和不变
            new = rnd.randrange(1, min(want, 40))
            a.set(new)
            src.set(want - new)
            yield 5
            if y.val != want:
                wrong.append(f"{a.val} + {b.val} = {y.val}")

    sim.run(until=1000)
    return wrong


for name, watch_part in (("盯着整个 sum", False), ("只盯着小节点 part", True)):
    wrong = [w for seed in range(200) for w in simulate(seed, watch_part)]
    print(f"{name}：10000 次里算错 {len(wrong)} 次" + (f"，例如 {wrong[0]}、{wrong[1]}" if wrong else ""))
