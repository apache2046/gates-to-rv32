"""步骤表的范围，收多紧？现在的四个电阻，要低到十分之一才算不对；电流差一倍才算不对。

name 是读数的名字，good 是标称值的板子上的读数。返回（下限，上限）：
    "断电 R +3V3" 欧姆，1e9 是超量程（OL）        "通电 I"、"USB I" 安培
    "通电 V TP3.1" 之类：伏。TP4.1、TP2.1、TP3.1 的标称值是 1.2、3.3、3.3
同一批好的板子，电阻、电流、电压自己就有出入，范围收得太紧，好板子也会被冤枉。
"""


def limits(name, good):
    if " R " in name:
        return good / 10, 9e9
    if name.endswith(" I"):
        return good / 2, good * 2
    return good - 0.3, good + 0.3
