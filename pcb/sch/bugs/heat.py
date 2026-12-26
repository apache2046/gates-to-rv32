"""把输入电压整个当成了压差：稳压器的发热 = 输入电压 × 电流。其实输出的那一份电压，是负载用掉的。"""
INTO = [("budget", "heat")]


def heat(reg, vin, ma, ta):
    watt = vin * ma / 1000
    return watt, ta + reg["theta"] * watt
