"""参考答案：对调的对象不要满地乱挑，越到后来挑得越近；
再加一种小动作，把一个单元挪进旁边的空格。"""
import math
import random

SITE, ROW = 0.46, 2.72


def improve(b, at, moves=600000, seed=2, hot=6.0, cold=0.04):
    rnd, at = random.Random(seed), dict(at)
    cells, same = list(b.width), {}
    for c in cells:
        same.setdefault(b.width[c], []).append(c)
    cost = {n: b.span(n, at) for n in b.nets}
    owner = dict.fromkeys(b.taps, "")        # 每一格现在归谁；空格不在里面

    def claim(where):
        for c, (r, s) in where.items():
            for x in range(s, s + b.width[c]):
                owner[r, x] = c

    def pick(a, far):
        """给单元 a 想一个动作，返回 {单元: 新的位置}；做不成就返回 None。"""
        (r, s), w, kind = at[a], b.width[a], rnd.random()
        if kind < 0.55:                      # 一样宽的两个对调，只在附近挑
            c = rnd.choice(same[w])
            r2, s2 = at[c]
            if c == a or abs(s2 - s) * SITE + abs(r2 - r) * ROW > far:
                return None
            return {a: (r2, s2), c: (r, s)}
        if kind < 0.8:                       # 和右边的邻居对调
            c = owner.get((r, s + w))
            return {c: (r, s), a: (r, s + b.width[c])} if c else None
        r2, s2 = r + rnd.randint(-2, 2), s + rnd.randint(-12, 12)
        if not (0 <= r2 < b.rows and 0 <= s2 <= b.sites - w):
            return None
        if any(owner.get((r2, x), a) != a for x in range(s2, s2 + w)):
            return None
        return {a: (r2, s2)}                 # 挪到附近一处空着的地方

    claim(at)
    for k in range(moves):
        f = k / moves
        t = hot * (cold / hot) ** f
        far = 6 + 70 * (1 - f) ** 2          # 对调的两个最多隔多远，µm
        new = pick(rnd.choice(cells), far)
        if not new:
            continue
        old = {c: at[c] for c in new}
        at.update(new)
        touched = {n for c in new for n, _, _ in b.pins[c]}
        now = {n: b.span(n, at) for n in touched}
        d = sum(now.values()) - sum(cost[n] for n in now)
        if d <= 0 or rnd.random() < math.exp(-d / t):
            cost.update(now)
            for c, (r, s) in old.items():
                for x in range(s, s + b.width[c]):
                    del owner[r, x]
            claim(new)
        else:
            at.update(old)
    return at
