"""练习 closing 的参考答案"""
import random


def missing(env):
    return {f"{p}.{b}" for p, b in env.cov.bins if not env.cov.hits[p, b]} - {"in_out.blocked+idle"}


def filling(env):
    """现在该往满里推，还是往空里放？哪边还有没碰到的仓就往哪边走，两边都没有就轮流"""
    holes = missing(env)
    high = any(k in h for h in holes for k in ("full", "high", "blocked"))
    low = any(k in h for h in holes for k in ("empty", "low"))
    if high != low:
        return high
    if env.cov.level >= 16:
        env.up = False
    elif env.cov.level == 0:
        env.up = True
    return getattr(env, "up", True)


def writes(env, n):
    for _ in range(n):
        holes = missing(env)
        if "cp_data.zero" in holes:
            data = 0x00
        elif "cp_data.ones" in holes:
            data = 0xFF
        else:
            data = random.randrange(256)
        gap = random.choice((0, 0, 0, 1)) if filling(env) else random.choice((0, 2, 4))
        yield gap, data


def reads(env, n):
    for _ in range(n):
        holes = missing(env)
        if "cp_stall.huge" in holes and env.cov.level > 0:       # 等得最久的仓，专门停一次
            gap = 14
        elif "cp_stall.long" in holes:
            gap = 7
        elif "cp_stall.short" in holes:
            gap = 3
        else:
            gap = random.choice((2, 3, 5)) if filling(env) else random.choice((0, 0, 0, 1))
        yield gap, 0
