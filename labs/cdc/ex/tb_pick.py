#!/usr/bin/env python3
"""检查 pick.txt：python3 ex/tb_pick.py ex/pick.txt。答错时只说这个选择会在哪里出问题，不说答案。"""
import re
import sys

NAMES = {"button": "按钮", "pixels": "像素", "tick": "定时脉冲", "command": "调试命令", "divisor": "分频数", "count": "计数值", "reset": "复位", "clock": "换时钟"}
KEY = dict(zip(NAMES, "14236578"))
# 选错时的提示：先看这一对有没有专门的话，没有就用这种结构一般的毛病
WHY = {("button", "2"): "它是电平，按住多久就高多久，不是一个周期宽的脉冲", ("button", "3"): "能用，但一位电平不需要这么重的办法",
       ("pixels", "3"): "握手一次来回要好几个周期，像素是每个周期都来的", ("pixels", "5"): "像素值相邻两个可以差很多位，不是一次加 1 的计数",
       ("pixels", "1"): "24 位各过各的同步器，到对面会拼成一个从来没有过的颜色",
       ("tick", "1"): "一个周期宽的脉冲，对面的时钟慢就会漏掉，快就会数好几遍", ("tick", "3"): "能用；不过没有数据要送，也不需要回话，有更轻的办法",
       ("command", "4"): "能送过去，但一次只有一条命令，还要等回话，不需要一个队列", ("command", "1"): "41 位各过各的同步器，会拼出一条从来没有下过的命令",
       ("command", "5"): "命令不是一次加 1 的计数，换成格雷码也不能保证只变一位",
       ("divisor", "1"): "多位的值一位一位同步，正在变的时候会读到错的；不过它用的时候根本不变", ("divisor", "5"): "它不是计数值，一次可以变很多位",
       ("divisor", "3"): "能用，但它在用的时候不变，可以更省", ("divisor", "4"): "能用，但它在用的时候不变，可以更省",
       ("count", "1"): "5 位二进制一起变的时候，会读到一个没有过的值", ("count", "3"): "能用，但计数值有一个特点：每次只加 1，可以更快",
       ("count", "4"): "FIFO 里面用的正是这个计数值，不能反过来靠 FIFO 送它", ("reset", "1"): "同步器要等时钟才动：时钟还没有起来的时候，复位就进不来"}
COMMON = {"1": "两级同步器只管一位电平", "2": "脉冲同步器只送“发生了一次”，不送数据", "3": "握手适合偶尔送一个字", "4": "FIFO 适合连着来的一串数据",
          "5": "格雷码只适合每次加 1 或减 1 的计数值", "6": "这条要求对面用它的时候绝对不变", "7": "这是专门给复位用的", "8": "这是专门给时钟用的"}


def main() -> int:
    got = dict(re.findall(r"^(\w+)[ \t]*=[ \t]*(\S*)", open(sys.argv[1], encoding="utf-8").read(), re.M))
    bad = 0
    for k, name in NAMES.items():
        a = got.get(k, "")
        if a == KEY[k]:
            print(f"  对    {name}")
            continue
        bad += 1
        print(f"  {'没填' if not a else '不对'}  {name}" + (f"：{WHY.get((k, a), COMMON.get(a, '请写 1 到 8 的编号'))}" if a else ""))
    print(f"FAIL  pick：还有 {bad} 处" if bad else "PASS  pick：八种都选对了")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
