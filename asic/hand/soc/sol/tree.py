"""参考答案：先照外框长的那一边对半切，切到每一组都带得动。
再一个一个地试：挪到隔壁组去，线会不会短一点。"""


def groups(ffs, load, limit):
    def cut(v):
        if load(v) <= limit:
            return [v]
        xs, ys = [ffs[i][0] for i in v], [ffs[i][1] for i in v]
        d = 0 if max(xs) - min(xs) > max(ys) - min(ys) else 1
        v = sorted(v, key=lambda i: ffs[i][d])
        n = 2                      # 至少要几份才带得动：照平均估，切的时候按份数分
        while load(v[:len(v) // n]) > limit:
            n += 1
        k = max(1, len(v) * (n // 2) // n)
        return cut(v[:k]) + cut(v[k:])

    out = []
    for e in sorted({f[2] for f in ffs}):
        mine = cut([i for i, f in enumerate(ffs) if f[2] == e])
        better = True
        while better and len(mine) > 1:
            better = False
            for a in mine:
                for i in list(a):
                    for b in mine:
                        if a is b or len(a) == 1 or load(b + [i]) > limit:
                            continue
                        rest = [j for j in a if j != i]
                        if load(rest) + load(b + [i]) < load(a) + load(b) - 1e-9:
                            a.remove(i)
                            b.append(i)
                            better = True
                            break
        out += mine
    return out
