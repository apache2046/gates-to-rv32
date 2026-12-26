"""忘了显示器里还有一个 75 Ω：没有它，两个电阻只会把电压平均，全亮就是 3.3 V。"""
INTO = [("dac", "level")]


def level(ohms, bits, pad=20.0, vdd=3.3):
    r = [x + pad for x in ohms]
    v = sum(vdd * b / x for b, x in zip(bits, r)) / sum(1 / x for x in r)
    return v, [(vdd * b - v) / x for b, x in zip(bits, r)]
