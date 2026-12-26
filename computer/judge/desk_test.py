"""查 make desk：开一个假的终端，替读者敲键，把它画出来的东西一格一格读回来。

    desk_test.py f|c --out 目录 [--swap 文件 …] --run --flash 文件 --sd 文件

1  窗口太小，要说清楚，不能硬画。
2  3 号程序画两张颜色表，每一格里写着自己的底色和字色，所以 256 种搭配该是什么颜色都知道。
3  Ctrl-A x 离开以后，终端要还回原来的样子。
"""
from __future__ import annotations

import fcntl
import os
import pty
import re
import select
import struct
import subprocess
import sys
import termios
import time
from pathlib import Path

from machine import COMP, ROOT, build

LIMIT = 120                                                        # 秒：再慢的电脑也该画完了
LEVELS = (0, 95, 135, 175, 215, 255)                               # 终端的 256 色里，每种原色的六档


def expected(c: int) -> tuple[int, int, int]:
    """0 – 15 号颜色的红、绿、蓝。本色 2/3 亮，加亮再添 1/3；只有 3 号的绿减半，成了棕色"""
    if c == 3:
        return 170, 85, 0
    return tuple(170 * (c >> k & 1) + 85 * (c >> 3) for k in range(3))


def shown(n: int) -> tuple[int, int, int]:
    n -= 16
    return LEVELS[n // 36], LEVELS[n // 6 % 6], LEVELS[n % 6]


def close(n: int, c: int) -> bool:
    return 16 <= n < 232 and all(abs(a - b) <= 10 for a, b in zip(shown(n), expected(c)))


class Terminal:
    """只认这个程序会说的几句话：到第几行的开头、换颜色、写字。格子是（字，字色，底色）"""

    def __init__(self, cmd: list[str], rows: int, cols: int) -> None:
        self.master, self.slave = pty.openpty()
        fcntl.ioctl(self.slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        self.before = self.settings()
        self.raw, self.t0 = b"", time.time()
        self.p = subprocess.Popen(cmd, cwd=ROOT, stdin=self.slave, stdout=self.slave,
                                  stderr=self.slave, start_new_session=True)

    def settings(self) -> dict:
        a = termios.tcgetattr(self.slave)
        a[3] &= ~getattr(termios, "PENDIN", 0)                     # macOS 在回到整行输入时自己置上的一位
        names = ("iflag", "oflag", "cflag", "lflag", "ispeed", "ospeed", "cc")
        return {**dict(zip(names, a)), "O_NONBLOCK": fcntl.fcntl(self.slave, fcntl.F_GETFL) & os.O_NONBLOCK}

    def pump(self, seconds: float) -> None:
        if select.select([self.master], [], [], seconds)[0]:
            self.raw += os.read(self.master, 65536)

    def screen(self) -> dict[int, list[tuple[str, int, int]]]:
        out = {}
        text = self.raw.decode("utf-8", "replace")
        for row, body in re.findall(r"\x1b\[(\d+);1H(.*?)(?=\x1b\[\d+;1H|\x1b\[\?|\Z)", text, re.S):
            cells, ink, ground = [], -1, -1
            for code, ch in re.findall(r"\x1b\[([0-9;]*)[mK]|(.)", body, re.S):
                if ch:
                    cells.append((ch, ink, ground))
                m = re.fullmatch(r"38;5;(\d+);48;5;(\d+)", code)
                if m:
                    ink, ground = int(m[1]), int(m[2])
            if len(cells) >= 80 or int(row) == 28:                 # 不够 80 格：这一行还没有收完
                out[int(row) - 1] = cells
        return out

    def until(self, what: str) -> dict:
        while True:
            self.pump(0.2)
            now = self.screen()
            if any(what in "".join(c[0] for c in line) for line in now.values()):
                return now
            if self.p.poll() is not None or time.time() - self.t0 > LIMIT:
                self.p.kill()
                last = "\n".join("  |" + "".join(c[0] for c in v).rstrip() for _, v in sorted(now.items()))
                raise SystemExit(f"{last}\nFAIL  desk：没有等到“{what}”")

    def type(self, keys: str) -> None:
        os.write(self.master, keys.encode())


def table(now: dict, row: int, col: int, ground: int, ink: int) -> None:
    ch, i, g = now[row][col]
    where = f"第 {row + 1} 行第 {col + 1} 格，底色 {ground:x}、字色 {ink:x}"
    if not close(g, ground):
        raise SystemExit(f"FAIL  desk：{where}：底色应当是 {expected(ground)}，画成了 {shown(g)}")
    if ink != ground and not (ch in f"{ground:x}{ink:x}" and close(i, ink)):
        raise SystemExit(f"FAIL  desk：{where}：字“{ch}”应当是 {expected(ink)}，画成了 {shown(i)}")


def main() -> None:
    args, rest = sys.argv[1:], []
    if "--run" in args:
        args, rest = args[:args.index("--run")], args[args.index("--run") + 1:]
    swaps = [args[i + 1] for i, a in enumerate(args) if a == "--swap"]
    out = Path(args[args.index("--out") + 1]).resolve() if "--out" in args else COMP / "build"
    exe = build(args[0], "desk.cpp", swaps=swaps, out=out, tag="+".join(sorted(Path(s).stem for s in swaps)))

    small = Terminal([str(exe), *rest], 24, 80)
    while small.p.poll() is None and time.time() - small.t0 < 20:
        small.pump(0.2)
    small.pump(0.2)
    if small.p.poll() != 2 or "28 行" not in small.raw.decode("utf-8", "replace"):
        small.p.kill()
        raise SystemExit("FAIL  desk：24 行的窗口装不下，它却没有说")

    t = Terminal([str(exe), *rest], 30, 100)
    t.until("Type ? for help.")
    t.type("r 3\r")
    now = t.until("Press a key.")
    now = t.until("Ctrl-A x")
    missing = [r + 1 for r in range(26) if r not in now]
    if missing:
        raise SystemExit(f"FAIL  desk：第 {missing} 行从来没有画过")
    for f in range(8):
        for b in range(16):
            for k in (1, 2):
                table(now, 3 + f, 5 + 4 * b + k, b, 8 + f)         # 上面一张：走串口，加亮的八种字色
            for k in (0, 1):
                table(now, 13 + f, 5 + 2 * b + k, b, f)            # 下面一张：直接写字符内存，另外八种
    t.type("\x01x")
    while t.p.poll() is None and time.time() - t.t0 < LIMIT:
        t.pump(0.2)
    t.pump(0.2)
    end = t.raw.decode("utf-8", "replace")
    if t.p.poll() != 0 or "\x1b[?25h" not in end or "\x1b[?1049l" not in end:
        t.p.kill()
        raise SystemExit("FAIL  desk：Ctrl-A x 以后没有好好离开")
    after = t.settings()
    changed = [f"{k}：{t.before[k]} → {after[k]}" for k in after if after[k] != t.before[k]]
    if changed:
        raise SystemExit("FAIL  desk：离开以后，终端的设置没有还回去。" + "；".join(changed))
    print("PASS  desk：招呼、256 种颜色搭配都认得出来，离开以后终端还是原来的样子")


if __name__ == "__main__":
    main()
