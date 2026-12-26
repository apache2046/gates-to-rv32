"""练习 fifty 的参考答案：二分查找。线宽和离平面的距离同一个量级，从 h / 20 找到 20 h 足够。"""
import field


def width(z0, h, t, er):
    lo, hi = h / 20, h * 20
    while hi / lo > 1.002:
        mid = (lo * hi) ** 0.5        # 按比例取中间：0.01 mm 和 1 mm 都要照顾到
        if field.one(mid, h, t, er)[0] > z0:
            lo = mid                  # 还太窄
        else:
            hi = mid
    return (lo * hi) ** 0.5
