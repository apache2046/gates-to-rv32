"""测试台的命令行：桌上放着第 N 号板，它有一处毛病。你说量哪里，它回答表上的数。

    python3 ask.py --board count4 --n 1 --ask "R +3V3, on, V +3V3, V U2.16, click SW1, look"
    python3 ask.py --board count4 --n 1                  不写 --ask：一句一句地问

要做的事用逗号隔开，次序就是做的次序；大小写都行：
    R 红 黑      电阻挡，要先断电。黑表笔不写就是 GND        D 红 黑    二极管挡，要先断电
    on 或 on 30  通电，限流 30 mA（不写：小板 50，大板 200）  off        断电
    V 红 黑      直流电压                                     I          电源送出多少毫安
    press SW1    按住         release SW1   松开              click SW1*5   按五下
    look         看灯                                         scope U1.35   示波器：低的时候、高的时候各几伏
    answer       不查了，告诉我是什么毛病
大板子还有：on usb 改用电脑供电；id 电脑隔着 USB 问 flash 是谁；burn 烧写，再松开复位。
点的写法：U2.16 是芯片的脚，U2.16p 是它底下的焊盘，+3V3、GND、CLK 是网络。0 号是好的板子；--good 1 在每个读数旁边印上好板子的读数。
"""
import board
import faults
import pick
from atlas import LEDS
from bench import Bench
from show import amps, given, ohms, option, table, volts

LIGHT = ("不亮", "很暗", "亮")
COUNTED = ("R", "D", "V", "I", "SCOPE", "ID", "BURN", "LOOK")                # 算一次测量的


class Desk:
    """桌子：一块板，和它的测试台。同样的动作可以对坏的和好的各做一遍。"""
    def __init__(self, b, fault):
        self.b, self.fault, self.t = b, fault, Bench(b, fault)

    def do(self, word, args):
        """做一件事，返回读数；动作没有读数，返回空字符串。"""
        t = self.t
        if word in ("R", "D"):
            if t.powered:
                return "要先断电：off"
            if word == "R":
                return ohms(t.ohm(*args[:2]))
            v = t.diode(*args[:2])
            return "OL" if v is None else volts(v)
        if word == "ON":
            usb = "usb" in [a.lower() for a in args]
            mA = next((float(a) for a in args if a.replace(".", "").isdigit()), 0)
            self.t = Bench(self.b, self.fault, mA / 1000 or None, usb).on()
            return ""
        if word == "OFF":
            t.off()
            return ""
        if word in ("PRESS", "RELEASE", "CLICK"):
            key, _, times = args[0].upper().partition("*")
            if self.b.parts[key].kind != "SW":
                raise KeyError(f"{key} 不是按键")
            for _ in range(int(times or 1)):
                if word != "RELEASE":
                    t.press(key)
                if word != "PRESS":
                    t.release(key)
            return ""
        if not t.powered:
            return "还没有通电：on" if word != "I" else amps(0)
        if word == "V":
            return volts(t.volt(*args[:2]))
        if word == "I":
            return amps(t.amps()) + ("，到限流了" if t.amps() > 0.995 * t.limit else "")
        if word == "LOOK":
            leds = args or LEDS[self.b.name]
            return "  ".join(f"{d} {LIGHT[t.lit(d)]}" for d in leds)
        if word == "SCOPE":
            lo, hi = t.swing(args[0])
            return f"{lo:.2f} 到 {hi:.2f} V" + ("，25 MHz" if hi - lo > 1 else "，不动")
        if word == "ID":
            return "ef 40 18" if t.flash_id() else "没有回答" if t.seen() else "电脑没有看见 USB 设备"
        if word == "BURN":
            if not t.flash_id():
                return "烧不进去"
            t.flash = True
            t.done = t.boots()
            t.settle()
            return f"D3 {LIGHT[t.lit('D3')]}"
        raise KeyError(word)


def run(desk, good, text, rows):
    """一句话，结果记进 rows：（第几表，做什么，读数，好板子的读数，一不一样）。返回要不要继续。"""
    word, *args = text.split()
    word = word.upper()
    if word in ("QUIT", "EXIT"):
        return False
    if word == "ANSWER":
        rows.append(("", "answer", desk.fault["say"] if desk.fault else "好的板子", "", ""))
        return False
    try:
        got = desk.do(word, args)
        ref = good.do(word, args) if good else ""
    except (KeyError, IndexError, TypeError) as e:
        got = ref = e.args[0] if isinstance(e, KeyError) and " " in str(e.args[0]) else f"听不懂“{text}”"
    number = str(1 + sum(r[0] != "" for r in rows)) if word in COUNTED else ""
    rows.append((number, text, got, ref, "不一样" if good and ref != got else ""))
    return True


def main():
    b = board.load(given("board", "count4"))
    every, n = faults.everything(b), int(given("n", "1"))
    desk = Desk(b, every[pick.which(b, every, n)] if n else None)
    good = Desk(b, None) if option("good", 0) else None
    head, rows, wide = ("", "做什么", f"{n} 号板", "好的板子", ""), [], 5 if good else 3
    if given("ask"):
        for text in given("ask").split(","):
            if text.strip() and not run(desk, good, text.strip(), rows):
                break
        table(head[:wide], [r[:wide] for r in rows], left=(1, 2, 3, 4))
        return
    print(f"{b.name}，{n} 号板，还没有通电。要量什么？（V U2.16 这样写；help 看全部；quit 走人）")
    while True:
        try:
            text = input("> ").strip()
        except EOFError:
            return
        if text.lower() == "help":
            print(__doc__.split("\n\n", 2)[2])
        elif text:
            before, more = len(rows), run(desk, good, text, rows)
            if len(rows) > before:
                print("  " + "   ".join(x for x in rows[-1][2:] if x), flush=True)
            if not more:
                return


if __name__ == "__main__":
    main()
