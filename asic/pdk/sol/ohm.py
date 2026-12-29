"""一根线走好几层，电阻和延迟各是多少。

route 是一段一段的走法，从驱动门开始，例如 [("met1", 10.0), ("met3", 500.0), ("met1", 10.0)]：
先在 met1 走 10 µm，上到 met3 走 500 µm，再下到 met1 走 10 µm。都用最细的线，两边的邻居都贴着最小间距。

可以用的：
    ohms("met1", 100)      这一层最细的线，100 µm 的电阻，Ω（按实际的宽度）
    farads("met1", 100)    这一层最细的线，100 µm 的电容，fF
    VIA["met3"]            met2 和 met3 之间一个过孔的电阻，Ω；从 met1 到 met3 要穿 VIA["met2"] 和 VIA["met3"]
"""
from readtech import METALS, lef_layers
from wire import farads, ohms

VIA = {m: lef_layers()[v]["RESISTANCE"][0] for v, m in zip(("via", "via2", "via3", "via4"), METALS[1:])}


def route_delay(route, rd, load):
    """返回（线和过孔的总电阻 Ω，延迟 ps）。

    延迟用埃尔莫的办法：沿着路走，每遇到一个电阻，加上“这个电阻 × 它后面全部的电容”，最后乘 0.69。
    驱动门的电阻 rd 后面是全部的线和 load。一段线自己的电容，平均有一半在它自己的电阻后面。
    Ω × fF 是千分之一皮秒。
    """
    after = sum(farads(m, n) for m, n in route) + load
    total, delay, last = 0.0, rd * after, None
    for m, n in route:
        if last and m != last:
            a, b = sorted((METALS.index(last), METALS.index(m)))
            up = sum(VIA[METALS[k]] for k in range(a + 1, b + 1))
            total, delay = total + up, delay + up * after
        r, c = ohms(m, n), farads(m, n)
        total, delay = total + r, delay + r * (after - c / 2)
        after, last = after - c, m
    return total, 0.69 * delay / 1000
