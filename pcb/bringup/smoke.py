"""第一次通电，限流的电源救了谁：同一处毛病，电源最多给几十毫安，和给几安，板上哪个零件会烧。

    python3 smoke.py --n 7           小板的 7 号，四种限流各通一次电
    python3 smoke.py --all 1         小板的全部毛病都这样试一遍，数一数有几种会烧东西
算法：解电路得到每个零件烧掉几瓦。芯片乘上手册给的热阻，得到比屋子里热多少度；0603 的电阻、电容和额定的 0.1 W 比。
这是一直通下去的结局，芯片热起来要几秒到一分钟，手快的来得及关。
"""
import board
import faults
import pick
from bench import FEED, Bench
from show import amps, answer, option, table, volts

THETA = {"74HC163": 73.0, "74LVC1G17": 357.0}     # 热阻，°C/W：SCLS298D 第 6 页，SCES351Y 第 5 页
HOT = 150.0                                       # 芯片里面最多 150 °C
RATED = 0.1                                       # 0603 电阻的额定功率，W（立创的商品页）
ROOM = 25.0
LIMITS = [0.02, FEED["count4"][3], 0.5, 3.0]


def worst(b, fault, limit):
    """（板上几伏，电源送出多少，最危险的零件，它几瓦，热到几度或者超过额定几倍，烧不烧）"""
    t = Bench(b, fault, limit=limit).on()
    top = (0.0, "", 0.0)
    for ref, w in t.heat().items():
        if ref in b.parts and ref in t.parts:
            theta = THETA.get(b.parts[ref].value)
            top = max(top, (w * theta / (HOT - ROOM) if theta else w / RATED, ref, w))
    danger, ref, w = top
    theta = THETA.get(b.parts[ref].value) if ref else None
    how = f"{ROOM + w * theta:.0f} °C" if theta else f"额定的 {w / RATED:.1f} 倍"
    return t.volt("+3V3"), t.amps(), ref, w, how, danger > 1


def main():
    b = board.load("count4")
    every = faults.everything(b)
    if option("all", 0):
        rows = []
        for limit in LIMITS:
            burnt = [f["say"] for f in every if worst(b, f, limit)[5]]
            rows.append((f"{1000 * limit:.0f} mA", len(burnt), burnt))
        if not answer({"all": len(every), "rows": rows}):
            table(("限流", f"{len(every)} 种毛病里，会烧掉零件的"), [r[:2] for r in rows])
            print("  " + "；".join(rows[-1][2]))
        return
    n = int(option("n", 7))
    fault = every[pick.which(b, every, n)]
    rows = [(limit, *worst(b, fault, limit)) for limit in LIMITS]
    if not answer({"n": n, "say": fault["say"], "rows": rows}):
        table(("限流", "板上还有", "电源送出", "最危险的", "几瓦", "一直通下去", ""),
              [(f"{1000 * a:.0f} mA", volts(v), amps(i), ref, f"{w:.3f}", how, "烧了" if burnt else "没事") for a, v, i, ref, w, how, burnt in rows], left=(3, 6))


if __name__ == "__main__":
    main()
