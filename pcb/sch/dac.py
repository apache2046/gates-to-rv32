"""几个电阻凑成的数模转换器：VGA 的一种颜色，芯片的两只脚各串一个电阻，汇到显示器里的 75 Ω 上。

    python3 dac.py                       390 和 820 Ω：四档各是几伏，每只脚多少电流
    python3 dac.py --HI 470 --LO 1000    换一对电阻
    python3 dac.py --PAD 100             芯片的脚自己有 100 Ω（FPGA 大约 20）
    python3 dac.py --best 1              在 E24 系列里试遍每一对，找出最好的
"""
from show import answer, given, option, rows, table

LOAD, VDD, WHITE = 75.0, 3.3, 0.7            # 显示器里的电阻；板上的电源；VGA 规定的白色
E24 = [10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30, 33, 36, 39, 43, 47, 51, 56, 62, 68, 75, 82, 91]


def level(ohms, bits, pad=20.0, vdd=VDD):
    """汇合点的电压，和每只脚送出的电流（负的是流进去）。
    每一路是一个电压源串着 (电阻 + 脚自己的电阻)。汇合点的电压 = 各路 V/R 之和 ÷ 各路 1/R 之和，显示器的 75 Ω 接地，也是一路。"""
    r = [x + pad for x in ohms]
    v = sum(vdd * b / x for b, x in zip(bits, r)) / (1 / LOAD + sum(1 / x for x in r))
    return v, [(vdd * b - v) / x for b, x in zip(bits, r)]


def levels(ohms, pad=20.0, vdd=VDD):
    """全部组合，从全 0 到全 1；ohms[0] 是最高位。"""
    n = len(ohms)
    return [level(ohms, [k >> (n - 1 - i) & 1 for i in range(n)], pad, vdd)[0] for k in range(1 << n)]


def error(ohms, pad=20.0):
    """离理想的台阶最远差多少伏：理想是 0 到 0.7 V 之间等分。"""
    v = levels(ohms, pad)
    return max(abs(a - WHITE * k / (len(v) - 1)) for k, a in enumerate(v))


def best(pad=20.0):
    """E24 系列、100 Ω 到 9.1 kΩ 里全部的一大一小，从好到坏。"""
    e = [x * m for m in (10, 100) for x in E24]
    return sorted((error((hi, lo), pad), hi, lo) for hi in e for lo in e if hi < lo)


def main():
    pad = option("PAD", 20)
    if given("best"):
        found = best(pad)
        if answer([[hi, lo, err] for err, hi, lo in found]):
            return
        print(f"芯片的脚自己 {pad:g} Ω。E24 系列里试了 {len(found)} 对，最好的五对：")
        table(["高位 Ω", "低位 Ω", "四档 V", "离等分最远 mV"],
              [[hi, lo, " ".join(f"{v:.3f}" for v in levels((hi, lo), pad)), f"{1000 * err:.0f}"] for err, hi, lo in found[:5]], left=(2,))
        return
    ohms = (option("HI", 390), option("LO", 820))
    out = []
    for k in range(4):
        bits = (k >> 1, k & 1)
        v, amps = level(ohms, bits, pad)
        out.append([f"{bits[0]}{bits[1]}", v, WHITE * k / 3, *(1000 * a for a in amps)])
    white = sum(out[3][3:])
    if answer({"rows": out, "white": white, "drivers": [[d["name"], d["pad"], levels(ohms, d["pad"])] for d in rows("pads.csv")]}):
        return
    print(f"高位 {ohms[0]:g} Ω，低位 {ohms[1]:g} Ω，芯片的脚自己 {pad:g} Ω")
    table(["两位", "显示器上 V", "等分应当是 V", "高位那只脚 mA", "低位那只脚 mA"],
          [[r[0], f"{r[1]:.3f}", f"{r[2]:.3f}", f"{r[3]:+.1f}", f"{r[4]:+.1f}"] for r in out])
    print(f"  离等分最远 {1000 * error(ohms, pad):.0f} mV；一种颜色全亮要 {white:.1f} mA，三种一起 {3 * white:.1f} mA")


if __name__ == "__main__":
    main()
