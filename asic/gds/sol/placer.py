"""练习 placer 的参考答案：模拟退火。"""
import math


def hpwl(net, pos):
    """一个网络的半周长。net 是一串名字，pos[名字] = (行, 列)。"""
    rows = [pos[n][0] for n in net]
    cols = [pos[n][1] for n in net]
    return max(rows) - min(rows) + max(cols) - min(cols)


def improve(pos, cells, slots, nets, rng):
    """pos：随便摆的起点，每个单元占一格，引脚的位置也在里面。cells：能挪的单元。slots：全部格子。
    返回改好的 pos。rng 是随机数发生器，用 rng.choice(…)、rng.random()，结果才能重现。"""
    # 每个单元连着哪些网络：挪它的时候只有这些会变
    of = {c: [n for n in nets if c in n] for c in cells}
    who = {pos[c]: c for c in cells}                         # 每个格子里是谁
    steps = 150000
    for k in range(steps):
        # “温度”从 3 降到 0.1：开始时乱走，最后只往好处走
        t = 3.0 * (0.1 / 3.0) ** (k / steps)
        a, s = rng.choice(cells), rng.choice(slots)
        b, home = who.get(s), pos[a]
        if b == a:
            continue
        # 两个单元都连着的网络只算一次
        touched = {id(n): n for n in of[a] + (of[b] if b else [])}.values()
        before = sum(hpwl(n, pos) for n in touched)
        pos[a] = s
        if b:
            pos[b] = home
        worse = sum(hpwl(n, pos) for n in touched) - before
        # 变长了也有机会留下，变得越长机会越小
        if worse <= 0 or rng.random() < math.exp(-worse / t):
            who[s] = a
            if b:
                who[home] = b
            else:
                del who[home]
        else:                                                # 不要，换回来
            pos[a] = home
            if b:
                pos[b] = s
    return pos
