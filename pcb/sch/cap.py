"""去耦电容：芯片忽然多要 50 mA，1.2 V 会跌多少？谁在什么时候顶上？

    python3 cap.py              三种接法，跌得最深多少，1.2 V 允许的是 60 mV
    python3 cap.py --FAR 40     芯片旁边的电容离得远，走线 40 mm
每一条供电的路，都是“电压源（或者电容）+ 电阻 + 电感”。电感让电流不能突然变，所以最快的那一口电，只有近的电容给得出来。
"""
from show import answer, option, rows, table

CAPS = {r["name"]: r for r in rows("caps.csv")}
MM = 0.43e-9                                # 走线每毫米的电感：G1 的板子上，表层的细线（下下章会算）
NEAR = 1.1e-9                               # 电容紧挨着引脚，焊盘旁边就打过孔到地：这一圈的电感
STEP, EDGE, V = 0.050, 1e-9, 1.2            # 多要 50 mA，在 1 ns 之内


def ways(far):
    """三种接法。每条路：(电容, 串联电阻, 串联电感)；第一条是稳压器，“电容”大得用不完。"""
    big, tiny = CAPS["4u7"], CAPS["100n"]
    one = lambda c, link: (c["farad"] * c["left"], c["esr"], c["esl"] + link)               # noqa: E731
    reg = (1.0, 0.05, 200e-9)               # 稳压器反应慢：几百千赫以上就管不动，用 200 nH 代表
    home = one(big, 30 * MM)                # 稳压器出口的 4.7 µF，离芯片 30 mm
    link = NEAR + far * MM
    return {"芯片旁边什么也没有": [reg, home], "加两只 100 nF": [reg, home, one(tiny, link), one(tiny, link)],
            "再加一只 4.7 µF": [reg, home, one(tiny, link), one(tiny, link), one(big, link)]}


def simulate(paths, end=50e-6):
    """[(秒, 芯片引脚上的电压)]。每条路的电流怎样变，由它两头的电压差除以电感决定；加起来永远等于芯片要的。"""
    amps, volts = [0.0] * len(paths), [V] * len(paths)
    g = sum(1 / ind for _, _, ind in paths)
    t, out = 0.0, []
    while t < end:
        dt = 0.02e-9 if t < 300e-9 else 0.4e-9
        slope = STEP / EDGE if t < EDGE else 0.0                                            # 芯片要的电流正在变多
        pin = (sum((v - r * i) / ind for v, i, (_, r, ind) in zip(volts, amps, paths)) - slope) / g
        for k, (c, r, ind) in enumerate(paths):
            amps[k] += (volts[k] - r * amps[k] - pin) / ind * dt
            volts[k] -= amps[k] / c * dt
        t += dt
        out.append((t, pin))
    return out


def main():
    far = option("FAR", 0)
    got = {name: simulate(p) for name, p in ways(far).items()}
    worst = {n: [1000 * (V - min(v for t, v in r if a <= t < b)) for a, b in ((0, 1.5e-9), (1.5e-9, 200e-9), (200e-9, 50e-6))] for n, r in got.items()}
    if answer({"rows": {n: [[1e9 * t, 1000 * (v - V)] for t, v in r[:15000:5] + r[15000::60]] for n, r in got.items()}, "worst": worst}):
        return
    print("芯片在 1 ns 之内多要 50 mA，它的引脚上最多跌多少毫伏（允许 60）" + (f"；电容离芯片 {far:g} mm" if far else ""))
    table(["", "头 1.5 ns", "到 0.2 µs", "0.2 µs 以后", ""], [[n, *(f"{x:.0f}" for x in w), "ok" if max(w) <= 60 else "跌过头了"] for n, w in worst.items()])


if __name__ == "__main__":
    main()
