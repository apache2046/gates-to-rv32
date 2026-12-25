#!/usr/bin/env python3
"""从 .lib 的开头抄出测量的定义：延迟、转换时间从哪里量到哪里，输入是什么形状（make thresholds）。"""
import re

from spicelib import LIB, LIBFILE, lib_text

WANT = [("input_threshold_pct_rise", "延迟：输入过百分之几开始计时"), ("output_threshold_pct_fall", "延迟：输出过百分之几停止计时"),
        ("slew_lower_threshold_pct_rise", "转换时间：从百分之几"), ("slew_upper_threshold_pct_rise", "转换时间：到百分之几"),
        ("slew_derate_from_library", "表里的转换时间要不要再乘一个系数"), ("driver_model", "输入的形状：ramp 是一条直线斜坡"), ("nom_voltage", "电源电压 V"), ("nom_temperature", "温度 °C")]

text = lib_text("tt")
head = text[:text.index("\n    cell (")]
print(f"{LIB}{LIBFILE['tt']}.lib")
for key, zh in WANT:
    v = re.search(rf"^    {key}\s*:\s*\"?([^\";]+)", head, re.M)[1].strip()
    if re.match(r"[\d.]+$", v):
        v = f"{float(v):g}"
    print(f"  {key:<30} {v:<6} {zh}")
