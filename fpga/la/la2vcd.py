"""把片上逻辑分析仪从串口送出来的一段文字变成 VCD，用 Surfer 或 GTKWave 打开。

    python3 la2vcd.py build/lascope.log -o build/la.vcd --mhz 25        从存下来的文字
    python3 la2vcd.py --port /dev/cu.usbserial-1101 --baud 115200 -o la.vcd      直接听串口，收到 END 为止

文字的格式：一行 “LA 样本数 触发的是第几个 每几个周期记一个”，每行 8 个十六进制数，最后 “END 校验和”。
前后可以有别的输出，不要紧。校验和不对就不写文件：串口丢了一个字，后面的波形全是错位的。
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import termios
import tty
from pathlib import Path

# 名字，最高位，最低位。和 soc/rtl/soc_top.sv 里 probe 的次序一致
PROBES = [("irq_external", 31, 31), ("irq_timer", 30, 30), ("uart_rx", 29, 29), ("uart_tx", 28, 28), ("i_valid", 27, 27), ("i_ready", 26, 26), ("i_rvalid", 25, 25),
          ("d_valid", 24, 24), ("d_ready", 23, 23), ("d_rvalid", 22, 22), ("d_write", 21, 21), ("trap", 20, 20), ("retire", 19, 19), ("pc", 18, 0)]


def parse(text: str) -> tuple[list[int], int, int]:
    m = re.search(r"^LA (\d+) (\d+) (\d+)\s*\n((?:[0-9a-f ]+\s*\n)+)END ([0-9a-f]{8})", text, re.M)
    if not m:
        sys.exit("没有找到完整的一段（LA … END）")
    words = [int(w, 16) for w in m[4].split()]
    total = 0
    for w in words:
        total = ((total << 5 | total >> 27) & 0xffffffff) ^ w
    if len(words) != int(m[1]) or total != int(m[5], 16):
        sys.exit(f"收到 {len(words)} 个样本，应当有 {m[1]} 个；校验和 {total:08x}，应当是 {m[5]}。串口丢了字，重来一次")
    return words, int(m[2]), int(m[3])


def vcd(words: list[int], trig: int, step: int, mhz: float) -> str:
    ps = round(1e6 / mhz) * step
    out = ["$timescale 1ps $end", "$scope module chip $end"]
    ids = [chr(33 + i) for i in range(len(PROBES) + 1)]
    out += [f"$var wire {hi - lo + 1} {c} {n}{f' [{hi - lo}:0]' if hi > lo else ''} $end" for c, (n, hi, lo) in zip(ids, PROBES)]
    out += [f"$var wire 1 {ids[-1]} trigger $end", "$upscope $end", "$enddefinitions $end"]
    last: list[int | None] = [None] * len(ids)
    for i, w in enumerate(words):
        now = [w >> lo & ((1 << (hi - lo + 1)) - 1) for _, hi, lo in PROBES] + [int(i == trig)]
        ch = [f"{v}{c}" if k == len(PROBES) or PROBES[k][1] == PROBES[k][2] else f"b{v:b} {c}" for k, (v, old, c) in enumerate(zip(now, last, ids)) if v != old]
        if ch:
            out += [f"#{i * ps}", *ch]
        last = now
    return "\n".join(out + [f"#{len(words) * ps}"]) + "\n"


def listen(port: str, baud: int) -> str:
    fd = os.open(port, os.O_RDWR | os.O_NOCTTY)
    tty.setraw(fd)
    attr = termios.tcgetattr(fd)
    attr[2] |= termios.CLOCAL | termios.CREAD
    attr[4] = attr[5] = getattr(termios, f"B{baud}")
    termios.tcsetattr(fd, termios.TCSANOW, attr)
    text = ""
    while not re.search(r"^END [0-9a-f]{8}", text, re.M):
        got = os.read(fd, 4096).decode("ascii", "replace")
        sys.stderr.write(got)
        text += got
    return text


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("log", nargs="?", type=Path)
    ap.add_argument("--port")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--mhz", type=float, default=25.0)
    ap.add_argument("-o", type=Path, required=True)
    a = ap.parse_args()
    if not a.log and not a.port:
        ap.error("要给一个文件，或者 --port")
    w, t, s = parse(listen(a.port, a.baud) if a.port else a.log.read_text(encoding="utf-8", errors="replace"))
    a.o.write_text(vcd(w, t, s, a.mhz), encoding="ascii")
    print(f"{len(w)} 个样本，触发在第 {t} 个，写到 {a.o}")
