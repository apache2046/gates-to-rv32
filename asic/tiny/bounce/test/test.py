# SPDX-License-Identifier: Apache-2.0
"""招牌的测试。RTL 和做完版图以后的门级网表用的是同一份。

做法是另写一个画图的模型（draw），照需求表算出每个像素应当是什么颜色，再和电路画出来的整幅画逐点比较。
模型不看 RTL 怎么写，只看需求。画面顺便存成 PNG，用眼睛再看一遍。
"""
import os
import struct
import zlib
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer

W, H, LINE, LINES = 640, 480, 800, 525
FONT = {
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "3": ("#####", "...#.", "..#..", "...#.", "....#", "#...#", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
}
OUT = Path(os.environ.get("FRAMES", "frames"))
KIND = "gl" if os.environ.get("GATES") == "yes" else "rtl"
SKIP = os.environ.get("SKIP", "").split(",")          # 想看看少了哪个测试会漏掉什么错误时用


class Model:
    """需求表里的画：位置、颜色、背景。每画完一幅走一步。"""

    def __init__(self):
        self.pos = [100, 60]
        self.dir = [1, 1]
        self.far = [640 - 192, 480 - 56]
        self.color = 6
        self.shift = 0

    def next(self, speed):
        for _ in range(speed + 1):
            hit = False
            for k in (0, 1):
                if not 0 <= self.pos[k] + self.dir[k] <= self.far[k]:
                    self.dir[k] = -self.dir[k]
                    hit = True
                self.pos[k] += self.dir[k]
            if hit:
                self.color = self.color % 7 + 1
        self.shift = (self.shift + 1) % 256

    def draw(self, pattern):
        """整幅画：每个像素一个 0 – 63 的数（红绿蓝各两位）。"""
        full = lambda n: ((n >> 2 & 1) * 48) | ((n >> 1 & 1) * 12) | ((n & 1) * 3)          # noqa: E731  三位颜色 → 六位
        rows = []
        for y in range(H):
            row = []
            for x in range(W):
                sx = (x + self.shift) % 256
                m = sx ^ (y % 256)
                if pattern == 0:
                    c = 0
                elif pattern == 1:
                    c = 0b000101 if (sx // 32 + y // 32) % 2 else 0b000001
                elif pattern == 2:
                    c = (m >> 7) << 4 | (m >> 6 & 1) << 2 | (m >> 4 & 3)
                else:
                    c = full(x // 64 % 8)
                row.append(c)
            rows.append(row)
        for r in range(7):
            text = "".join(FONT[ch][r] + "." for ch in "RV32")
            for k, t in enumerate(text):
                if t == "#":
                    for y in range(self.pos[1] + 8 * r, self.pos[1] + 8 * r + 8):
                        x0 = self.pos[0] + 8 * k
                        rows[y][x0:x0 + 8] = [full(self.color)] * 8
        return rows


def png(path, rows):
    """把一幅画存成 PNG：红绿蓝各两位，放大成 0、85、170、255。"""
    pal = b"".join(bytes((85 * (c >> 4), 85 * (c >> 2 & 3), 85 * (c & 3))) for c in range(64))
    raw = zlib.compress(b"".join(b"\0" + bytes(r) for r in rows), 9)
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))      # noqa: E731
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", len(rows[0]), len(rows), 8, 3, 0, 0, 0)) + chunk(b"PLTE", pal) + chunk(b"IDAT", raw) + chunk(b"IEND", b""))


async def start(dut, ui):
    cocotb.start_soon(Clock(dut.clk, 40, unit="ns").start())
    dut.ena.value = 1
    dut.ui_in.value = ui
    dut.uio_in.value = 0
    dut.record.value = 0
    dut.rst_n.value = 0
    for _ in range(5):
        await RisingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1


async def finish():
    """测试的最后一步如果是写信号，这一版 Icarus 会在退出时崩溃，虽然测试全都通过。多等几纳秒就好。"""
    await Timer(7, unit="ns")


async def frame(dut, first, lines=LINES, top=0):
    """收一幅画：从复位（或上一幅的末尾）开始，每行 800 个周期。返回画面，顺便检查同步信号和黑边。
    lines：只收这么多行；top：从第几行收起。一整幅要仿真四十二万个周期，能少画就少画。"""
    if first:
        await RisingEdge(dut.clk)                     # 输出晚一个周期：第 0 个像素从这个沿之后才在引脚上
    dut.record.value = 1
    await Timer(40 * LINE * lines - 1, unit="ns")
    dut.record.value = 0
    await Timer(1, unit="ns")                         # 让 tb.v 关上文件；这 1 ns 里没有时钟沿
    v = Path("frame.hex").read_text().split()
    assert len(v) == LINE * lines, f"只记到 {len(v)} 个周期"
    k = next((k for k, s in enumerate(v) if "x" in s or "z" in s), None)
    assert k is None, f"第 {k} 个周期输出里有 x：{v[k]}"
    v = [int(s, 16) for s in v]
    sync = lambda x, y: (x < 656 or x >= 752) << 7 | (y < 490 or y >= 492) << 3                  # noqa: E731
    want = [sync(x, y) for y in range(top, top + lines) for x in range(LINE)]
    bad = [k for k in range(len(v)) if v[k] & 0x88 != want[k]]
    assert not bad, f"同步信号不对，一共 {len(bad)} 处，第一处在第 {top + bad[0] // LINE} 行第 {bad[0] % LINE} 个像素"
    dark = [k for k in range(len(v)) if v[k] & 0x77 and (k % LINE >= W or top + k // LINE >= H)]
    assert not dark, f"画面之外不是黑的，一共 {len(dark)} 处，第一处在第 {top + dark[0] // LINE} 行第 {dark[0] % LINE} 个像素"
    rgb = [(c & 1) << 5 | (c >> 4 & 1) << 4 | (c >> 1 & 1) << 3 | (c >> 5 & 1) << 2 | (c >> 2 & 1) << 1 | c >> 6 & 1 for c in range(256)]
    return [[rgb[c] for c in v[y * LINE:y * LINE + W]] for y in range(min(H - top, lines))]


def same(got, want, what, top=0):
    diff = [(x, y) for y in range(len(got)) for x in range(W) if got[y][x] != want[top + y][x]]
    assert not diff, f"{what}：{len(diff)} 个像素不对，第一个在第 {top + diff[0][1]} 行第 {diff[0][0]} 个，画成了 {got[diff[0][1]][diff[0][0]]:06b}，应当是 {want[top + diff[0][1]][diff[0][0]]:06b}"


TOP = 140                                             # 招牌一开始在第 60 – 115 行，画到第 140 行就够看它了


async def picture(dut, pattern, speed, sizes):
    """从复位开始连画几幅，每一幅都和模型比。sizes：每一幅画多少行；除了最后一幅，都要画满才接得上。"""
    await start(dut, pattern | speed << 2)
    m = Model()
    for k, lines in enumerate(sizes):
        got = await frame(dut, k == 0, lines)
        png(OUT / f"{KIND}_p{pattern}_f{k}.png", got)
        same(got, m.draw(pattern), f"图案 {pattern} 第 {k} 幅")
        m.next(speed)
        dut._log.info(f"图案 {pattern} 第 {k} 幅：{W * len(got)} 个像素全部正确")
    await finish()


@cocotb.test()
async def test_xor(dut):
    """异或花纹，每幅走 4 个像素。先画满一幅，再画下一幅的开头：位置、背景的移动、同步、黑边都在里面。"""
    await picture(dut, 2, 3, [LINES, TOP])


@cocotb.test()
async def test_backgrounds(dut):
    """另外三种背景，各画开头几行。"""
    for p in (0, 1, 3):
        await picture(dut, p, 0, [TOP])


@cocotb.test()
async def test_pause(dut):
    """暂停：下一幅和这一幅一样，招牌和背景都没有动。"""
    await start(dut, 0x82)
    m = Model()
    for k, lines in enumerate([LINES, TOP]):
        same(await frame(dut, k == 0, lines), m.draw(2), f"暂停时的第 {k} 幅")
    await finish()


@cocotb.test(skip=KIND == "gl" or "test_edges" in SKIP)
async def test_edges(dut):
    """撞到边：掉头、换颜色。招牌每幅最多走 4 个像素，要一百多幅才走到边，一幅一幅画太慢。
    直接改电路里的行计数器，跳过中间的行：每幅只走最后几行，让位置照常更新；撞过以后真的画出招牌所在的那几行。
    每一幅换一种速度，四种速度都在里面。门级网表里没有这个计数器的名字，所以只在 RTL 上做。"""
    pattern = 0
    await start(dut, pattern)
    vga = dut.user_project.u_screen.u_vga
    m, seen = Model(), 0
    for k in range(700):
        await FallingEdge(dut.clk)
        speed = k % 4
        dut.ui_in.value = pattern | speed << 2
        vga.x.value, vga.y.value = 798, 479           # 下一行就是第 480 行：位置在那里更新
        await Timer(40 * (2 + LINE * (speed + 1)), unit="ns")
        was = m.color
        m.next(speed)
        if m.color != was:                            # 模型说撞到了：画出这几行，看位置和颜色
            seen += 1
            top = max(0, m.pos[1] - 4)
            await FallingEdge(dut.clk)
            vga.x.value, vga.y.value = 799, top - 1 if top else LINES - 1
            await RisingEdge(dut.clk)
            await RisingEdge(dut.clk)                 # 输出晚一个周期
            lines = min(64, H - 1 - top)              # 不要画到第 480 行，那里位置又会往前走
            same(await frame(dut, False, lines, top), m.draw(pattern), f"第 {seen} 次撞边以后（第 {k + 1} 幅）", top)
        if seen == 5:
            break
    assert seen == 5, f"七百幅里只撞了 {seen} 次"
    dut._log.info(f"撞了 5 次边，一共 {k + 1} 幅，每次的位置和颜色全部正确")
    await finish()


@cocotb.test()
async def test_reset(dut):
    """画完一幅，位置和背景都动过了，第二幅画到招牌中间时复位：马上从左上角重新开始，招牌回到原处。没有用到的引脚一直是 0。"""
    pattern = 1
    await start(dut, pattern | 3 << 2)
    await Timer(40 * (LINE * (LINES + 90) + 345), unit="ns")
    await FallingEdge(dut.clk)
    dut.rst_n.value = 0
    await FallingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1
    same(await frame(dut, True, TOP), Model().draw(pattern), "复位之后")
    dut._log.info("画到一半复位，画面从头开始，招牌回到原处，全部正确")
    assert int(dut.uio_oe.value) == 0 and int(dut.uio_out.value) == 0
    await finish()
