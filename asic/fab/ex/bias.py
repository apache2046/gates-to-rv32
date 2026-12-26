"""练习 bias：掩膜上画多宽，印出来才正好？"""


def mask_width(target, pitch, print_it):
    """target 是想印出来的线宽，pitch 是线的周期，都是 nm。返回掩膜上该画的线宽，印出来的误差不超过 1 nm。

    print_it(w) 会告诉你：掩膜上画 w 宽，印出来是多宽。画得越宽，印出来也越宽。
        返回 0        线太细，没有印出来
        返回 pitch    和旁边的线连成了一片
    每条线最多调用 60 次。怎样画都印不出来的时候，返回 None。
    """
    return target                                   # 现在是想要多宽就画多宽
