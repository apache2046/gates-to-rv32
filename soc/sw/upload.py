#!/usr/bin/env python3
"""把一个映像（sw/image.py 生成的 .img）从串口送给启动 ROM，然后当终端用，按 Ctrl-] 退出。

    python3 -B sw/upload.py build/hello.img --port /dev/cu.usbserial-1101 --baud 115200      真的板子：先运行它，再按复位
    python3 -B sw/upload.py build/hello.img --sim build/sim/…/sim build/empty.bin            没有板子：对面换成仿真程序

经过：一直送字母 U（敲门）→ 启动 ROM 复位后听见，回答 serial 和一个问号 → 送映像 → 回答 ok，跳过去执行。
"""
from __future__ import annotations

import argparse
import os
import pty
import select
import subprocess
import sys
import termios
import time
import tty
from pathlib import Path


def open_port(path: str, baud: int) -> int:
    fd = os.open(path, os.O_RDWR | os.O_NOCTTY)
    tty.setraw(fd)
    attr = termios.tcgetattr(fd)
    attr[2] |= termios.CLOCAL | termios.CREAD                       # 不管调制解调器的控制线
    attr[4] = attr[5] = getattr(termios, f"B{baud}")
    termios.tcsetattr(fd, termios.TCSANOW, attr)
    return fd


class Link:
    """串口的这一头。sim 为真时对面是仿真程序的终端，它把 Ctrl-A 当成自己的命令键，要连着送两个才算一个。"""

    def __init__(self, fd: int, sim: bool):
        self.fd, self.sim = fd, sim

    def send(self, data: bytes) -> None:
        data = data.replace(b"\x01", b"\x01\x01") if self.sim else data
        while data:
            data = data[os.write(self.fd, data[:256]):]

    def recv(self, wait: float) -> bytes:
        if not select.select([self.fd], [], [], wait)[0]:
            return b""
        try:
            return os.read(self.fd, 4096)
        except OSError:                                             # 对面关掉了
            return b""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image", type=Path)
    ap.add_argument("--port")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--timeout", type=float, default=60, help="几秒没有等到启动 ROM 就放弃")
    ap.add_argument("--no-terminal", action="store_true", help="送完以后把程序的输出打印出来，不接键盘")
    ap.add_argument("--sim", nargs=argparse.REMAINDER, help="仿真程序和它的选项")
    a = ap.parse_args()
    data, proc = a.image.read_bytes(), None
    if a.sim:
        master, slave = pty.openpty()
        tty.setraw(slave)                                           # 一个字节也不许终端驱动自作主张：不回显，不解释控制字符
        proc = subprocess.Popen(a.sim, stdin=slave, stdout=slave, stderr=subprocess.STDOUT)
        os.close(slave)
        link = Link(master, True)
    elif a.port:
        link = Link(open_port(a.port, a.baud), False)
    else:
        ap.error("要给 --port 或者 --sim")

    seen, asked, sent, t0 = b"", False, 0.0, time.time()
    while not asked:                                                # 敲门，直到听见问号
        if time.time() - t0 > a.timeout:
            sys.exit("没有回答。板子复位了吗？波特率对吗？")
        if time.time() - sent > 0.002:
            link.send(b"U")
            sent = time.time()
        got = link.recv(0.002)
        sys.stdout.write(got.decode("utf-8", "replace"))
        seen += got
        asked = b"serial" in seen and b"?" in seen.split(b"serial", 1)[1]
    link.send(data)
    sys.stdout.write(f"\n[送出 {len(data)} 个字节]\n")
    sys.stdout.flush()

    if a.no_terminal or not sys.stdin.isatty():                     # 只看输出，直到对面结束
        quiet = time.time()
        while time.time() - quiet < (5 if proc is None else 30):
            got = link.recv(0.2)
            if got:
                sys.stdout.write(got.decode("utf-8", "replace").replace("\r\n", "\n"))
                sys.stdout.flush()
                quiet = time.time()
            elif proc is not None and proc.poll() is not None:
                break
    else:
        old = termios.tcgetattr(sys.stdin)
        try:
            tty.setraw(sys.stdin)
            while True:
                ready = select.select([sys.stdin, link.fd], [], [])[0]
                if link.fd in ready:
                    got = link.recv(0)
                    if not got:
                        break
                    os.write(1, got.replace(b"\n", b"\r\n"))
                if sys.stdin in ready:
                    key = os.read(sys.stdin.fileno(), 64)
                    if b"\x1d" in key:
                        break
                    link.send(key)
        finally:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old)
    if proc is not None:
        return proc.wait(timeout=30)
    return 0


if __name__ == "__main__":
    sys.exit(main())
