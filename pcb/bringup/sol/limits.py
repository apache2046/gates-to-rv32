"""电阻收到七成，电流收到两三成，电压照稳压器的误差加上表的误差。上限也有用：电阻忽然变大，说明有人没有接上。"""


def limits(name, good):
    if " R " in name:
        return (1e7, 2e9) if good > 1e8 else (0.6 * good, 1.6 * good)
    if name.endswith(" I"):
        return 0.75 * good, 1.25 * good
    if name.endswith(("TP4.1", "TP2.1", "TP3.1")):
        return 0.98 * good - 0.002, 1.02 * good + 0.002
    if good > 1:
        return good - 0.1, good + 0.1
    return -0.01, good + 0.03
