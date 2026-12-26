"""能拖就拖：装得下就接着用，装不下了，在这一次开袋之前烘。早烘不会让后面多出时间，所以次数最少。"""


def bakes(limit, outs):
    used, when = 0, []
    for k, h in enumerate(outs, 1):
        if h > limit:
            return None
        if used + h > limit:
            when.append(k)
            used = 0
        used += h
    return when
