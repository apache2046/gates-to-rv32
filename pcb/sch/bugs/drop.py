"""不管要送多少电流，都拿满电流时的压差去卡。AP2112K 送 150 mA 只要高出 0.1 V，这样一来变成 0.4 V，好端端的一只就给退掉了。"""
INTO = [("budget", "drop")]


def drop(reg, ma):
    return reg["drop"][-1][1]
