# SPDX-License-Identifier: Apache-2.0
"""音乐盒的验收测试，只看需求表，不看 RTL 怎么写。RTL 和做完版图以后的门级网表用的是同一份。

时钟是 100 kHz，一个周期 10 µs。声音和灯的每一次变化由 tb.v 记进 edges.txt，这里照着它量音高、量时间、量亮度。
"""
import os
import shutil
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer

HZ = 100_000
OUT = Path(os.environ.get("FRAMES", "frames"))         # 录下来的一遍留在这里，make wav 把它变成能听的文件
PITCH = {"C": 261.63, "D": 293.66, "E": 329.63, "F": 349.23, "G": 392.00, "A": 440.00}
TUNE = [(n, 1) for n in "CCGGAA"] + [("G", 2)] + [(n, 1) for n in "FFEEDD"] + [("C", 2)]      # 音名，几拍；一拍 0.25 s
BEAT = HZ // 4


async def start(dut, play):
    cocotb.start_soon(Clock(dut.clk, 10, unit="us").start())
    dut.ena.value = 1
    dut.ui_in.value = play
    dut.uio_in.value = 0
    dut.record.value = 0
    dut.rst_n.value = 0
    for _ in range(5):
        await RisingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1


async def listen(dut, cycles):
    """听一段：返回 [(第几个周期, 声音, 灯), …]，只有变化的那些时刻。"""
    dut.record.value = 1
    await Timer(10 * cycles, unit="us")
    dut.record.value = 0
    await Timer(1, unit="us")
    rows = [x.split() for x in Path("edges.txt").read_text().splitlines()]
    assert all(a in "01" and b in "01" for _, a, b in rows), "输出里有 x 或 z"
    return [(int(t), int(a), int(b)) for t, a, b in rows]


def notes(rows):
    """把声音的翻转分成一个一个的音：[(从哪个周期开始, 到哪里结束, 频率)]。安静超过 8 ms 就算一个音结束了。
    最后一次翻转不用来算频率：音在半路上被掐断时，它来得比较早。"""
    flips = [t for (t, a, _), (_, p, _) in zip(rows[1:], rows) if a != p]
    out, cur = [], []
    for t in flips:
        if cur and t - cur[-1] > HZ // 125:
            out.append(cur)
            cur = []
        cur.append(t)
    if cur:
        out.append(cur)
    return [(c[0], c[-1], (len(c) - 2) / 2 / ((c[-2] - c[0]) / HZ)) for c in out if len(c) > 4]


def check_notes(got, want, name):
    assert len(got) >= len(want), f"{name}：应当听到 {len(want)} 个音，只听到 {len(got)} 个"
    at = got[0][0]
    for k, ((t0, t1, f), (n, beats)) in enumerate(zip(got, want), 1):
        assert abs(f / PITCH[n] - 1) <= 0.01, f"{name}：第 {k} 个音是 {f:.1f} Hz，{n}4 应当是 {PITCH[n]:.1f} Hz，差了 {(f / PITCH[n] - 1) * 100:+.1f}%"
        assert abs(t0 - at) <= HZ // 100, f"{name}：第 {k} 个音在 {t0 / HZ:.3f} s 开始，应当在 {at / HZ:.3f} s"
        at += beats * BEAT
        quiet = (at - t1) / HZ
        assert 0.018 <= quiet <= 0.042, f"{name}：第 {k} 个音后面断开了 {quiet * 1000:.0f} ms，应当是 20 到 40 ms"


@cocotb.test()
async def test_tune(dut):
    """M2 – M5：十四个音，音高、长短、中间的断开；放完一遍从头再来。顺便量灯：M6。"""
    await start(dut, 1)
    rows = await listen(dut, 16 * BEAT + BEAT)
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copyfile("edges.txt", OUT / "tune.txt")
    check_notes(notes(rows), TUNE + TUNE[:1], "放音乐")
    dut._log.info("十四个音的音高和长短全部正确，放完又从头开始")
    # 灯：先从上升沿之间最常见的间隔认出 PWM 的周期，再一个周期一个周期地量亮度
    led = [(t, b) for (t, _, b), (_, _, p) in zip(rows[1:], rows) if b != p]
    ups = [t for t, b in led if b]
    gaps = sorted(b - a for a, b in zip(ups, ups[1:]))
    assert gaps, "灯一直没有变"
    per = gaps[len(gaps) // 2]
    assert HZ / per >= 200, f"灯的 PWM 只有 {HZ / per:.0f} Hz，会看见闪"
    ends = [t for t, b in led if not b]
    duty, k = [], 0
    for t in ups:
        while k < len(ends) and ends[k] < t:
            k += 1
        if k < len(ends):
            duty.append((t, min(1.0, (ends[k] - t) / per)))
    jump = max(abs(b[1] - a[1]) for a, b in zip(duty, duty[1:]))
    assert jump <= 3 / 256, f"灯的亮度跳了一下：相邻两次差了 {jump * 100:.1f}%"
    assert min(d for _, d in duty) <= 0.05 and max(d for _, d in duty) >= 0.95, "灯没有从最暗亮到最亮"
    tops = [t for t, d in duty if d >= max(x for _, x in duty) - 1e-9]
    waves = [b - a for a, b in zip(tops, tops[1:]) if b - a > HZ // 2]
    assert waves and 2.0 <= waves[0] / HZ <= 3.0, "灯一个来回要 2 到 3 秒" + (f"，现在是 {waves[0] / HZ:.2f} 秒" if waves else "")
    dut._log.info(f"灯：PWM {HZ / per:.0f} Hz，亮度平滑，一个来回 {waves[0] / HZ:.2f} 秒，全部正确")


@cocotb.test()
async def test_silence(dut):
    """M2：不放的时候一点声音也没有；再打开，从第一个音重新开始，不是接着上次的地方。"""
    await start(dut, 1)
    await listen(dut, 3 * BEAT)                      # 放到第三个音的时候关掉
    dut.ui_in.value = 0
    await Timer(20, unit="us")
    rows = await listen(dut, BEAT)
    assert all(a == 0 for _, a, _ in rows), "ui_in[0] = 0 以后还有声音，或者停在了 1"
    dut.ui_in.value = 0xFF                           # 别的输入脚不应当有影响
    rows = await listen(dut, 3 * BEAT)
    got = notes(rows)
    assert got, "重新打开以后一直没有声音"
    assert got[0][0] < HZ // 100, f"重新打开以后过了 {got[0][0] / HZ:.3f} s 才出声"
    check_notes(got[:2], TUNE[:2], "重新打开")
    dut._log.info("关掉以后安静，再打开从头放，全部正确")


@cocotb.test()
async def test_reset(dut):
    """M1：放到一半复位，音乐从第一个音、灯从最暗重新开始。"""
    await start(dut, 1)
    await listen(dut, 2 * BEAT + BEAT // 3)          # 第三个音放到一半，灯也已经亮起来了
    await FallingEdge(dut.clk)
    dut.rst_n.value = 0
    for _ in range(3):
        await FallingEdge(dut.clk)
    dut.rst_n.value = 1
    rows = await listen(dut, 3 * BEAT)
    got = notes(rows)
    assert got and got[0][0] < HZ // 100, "复位以后没有马上从头放"
    check_notes(got[:2], TUNE[:2], "复位以后")
    on = sum(min(t1, HZ // 20) - t0 for (t0, _, b), (t1, _, _) in zip(rows, rows[1:]) if b and t0 < HZ // 20)
    assert on <= HZ // 20 * 0.1, f"复位以后灯应当从最暗开始，头 50 ms 里却亮了 {on / (HZ // 20) * 100:.0f}% 的时间"
    dut._log.info("放到一半复位，音乐和灯都从头开始，全部正确")


@cocotb.test()
async def test_pins(dut):
    """M7：没有用到的输出是 0，方向只有第 7 位是输出。"""
    await start(dut, 1)
    for _ in range(50):
        await Timer(1230, unit="us")
        assert int(dut.uio_oe.value) == 0x80, f"uio_oe 是 {dut.uio_oe.value}，应当是 10000000"
        assert int(dut.uo_out.value) & 0xFE == 0 and int(dut.uio_out.value) & 0x7F == 0, "没有用到的输出不是 0"
    await Timer(7, unit="us")
