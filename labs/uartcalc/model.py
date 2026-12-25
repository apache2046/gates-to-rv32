#!/usr/bin/env python3
"""串口计算器的标准答案：一条算式（等号之前的那一串字符）应当怎样回答。

    python3 model.py "12*34= 5/0= 1+2+3="      直接问一问
"""
from __future__ import annotations

import re
import sys

LIMIT = 65535


def answer(text: str, broken: bool = False) -> str | None:
    """text 不含等号；broken 表示里面有字节没有收好。返回回答（含换行），空的算式返回 None。"""
    t = re.sub(r"[ \r\n]", "", text)
    if not t and not broken:
        return None
    m = re.fullmatch(r"(\d+)([-+*/])(\d+)", t, re.A)
    if broken or not m:
        return "?\n"
    a, op, b = int(m[1]), m[2], int(m[3])
    if a > LIMIT or b > LIMIT:
        return "!\n"
    if op == "/" and b == 0:
        return "/\n"
    return str({"+": a + b, "-": a - b, "*": a * b, "/": a // b if b else 0}[op]) + "\n"


def talk(text: str) -> str:
    """一整段输入（可以有好几个等号）收到的全部回答。"""
    return "".join(answer(part) or "" for part in text.split("=")[:-1])


if __name__ == "__main__":
    for part in " ".join(sys.argv[1:]).split("=")[:-1]:
        print(f"  {part.strip() + '=':<20}{(answer(part) or '（不回答）').strip()}")
