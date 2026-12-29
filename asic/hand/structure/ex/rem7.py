"""x 除以 7 的余数，x 有 32 位。现在用的是直接写百分号的 RTL，又大又慢。

build() 返回一份网表。怎样得到它由你决定：
    helper.synth("rem7", "RTL 文件的路径")   用十来种省面积的设置综合，取最小的
    helper.polish(m, 目标 ps)                在一份网表上接着打磨（一两分钟）
    helper.C.Net(…)                          一个单元一个单元地搭
"""
from pathlib import Path

import helper

HERE = Path(__file__).resolve().parent


def build():
    return helper.synth("rem7", HERE / "rem7.sv")
