"""参考答案：画得越宽印得越宽，所以对半找。最后还要再印一次确认，因为有的线怎样画都印不出来。"""


def mask_width(target, pitch, print_it):
    lo, hi = 0.0, pitch
    for _ in range(16):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if print_it(mid) < target else (lo, mid)
    return hi if abs(print_it(hi) - target) <= 1 else None
