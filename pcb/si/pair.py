"""差分对：USB 的 D+ 和 D−。两根线多宽、隔多远，差分阻抗才是 90 Ω；一长一短又会怎样。

    python3 pair.py                          四层板外层的几种截面，再看两根线长短不一
    python3 pair.py --w 0.3 --gap 0.2        只算一种截面（mm；--h、--er 也能改）
"""
import sys

import field
import net
from line import ramp
from show import answer, given, option, plant, table

H, T, ER = 0.2104, 0.035, 4.4
SWING, EDGE = 0.4, 0.5e-9 / 0.8                   # 高速 USB：每根线摆 0.4 V；边沿 10 – 90 % 不快于 0.5 ns


def shape(w, gap, h, er):
    """差分阻抗：两根一升一降，信号夹在两根之间，是奇模的两倍。共模阻抗：两根并成一根，是偶模的一半。"""
    (even, _), (odd, ps) = field.two(w, gap, h, T, er)
    return 2 * odd, even / 2, ps


def common(late):
    """一根比另一根晚到 late 秒。D+ 升、D− 降，两根的平均值本来一动不动；现在它最多偏多少伏？"""
    up = ramp(SWING, EDGE)
    times = [k * 1e-12 for k in range(3000)]
    middle = [(up(t) + SWING - up(max(t - late, 0.0))) / 2 for t in times]
    return max(middle) - SWING / 2


def main():
    plant(field, sys.modules[__name__])
    h, er = option("--h", H), option("--er", ER)
    alone = given("--w")
    shapes = [(option("--w", 0.3), option("--gap", 0.2))] if alone else [
        (0.15, 0.15), (0.20, 0.20), (0.30, 0.20), (0.35, 0.30), (0.35, 1.50)]
    out = [(w, gap, *shape(w, gap, h, er), field.one(w, h, T, er)[0]) for w, gap in shapes]
    if answer({"rows": out}):
        return
    print(f"外层，离平面 {h:g} mm，εr {er:g}。高速 USB 要 90 Ω")
    table(("线宽 mm", "边到边 mm", "差分 Ω", "共模 Ω", "单独一根 Ω"),
          [(f"{w:.2f}", f"{g:.2f}", f"{d:.0f}", f"{c:.0f}", f"{one:.0f}") for w, g, d, c, _, one in out])
    if not alone:
        ps = out[2][4]
        print("\n两根线长短差一点，共模就冒出来（每根摆 400 mV，边沿 0.5 ns）")
        table(("差多少 mm", "晚到 ps", "共模 mV"),
              [(mm, f"{mm * ps:.0f}", f"{1e3 * common(mm * ps * 1e-12):.0f}") for mm in (1, 5, 20, 100)])
        print("我们的板子，从插座到 U4：" + "，".join(f"{n} {net.far('USB_D' + x, 'U4'):.2f} mm" for n, x in (("D+", "P"), ("D−", "M"))))


if __name__ == "__main__":
    main()
