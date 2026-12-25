"""converge.py 用的测试：每碰到一个新的仓，就记下这时对上了几笔。"""
import json
import os
from pathlib import Path

import closing                                     # 练习 closing 的参考答案：会看覆盖率的激励
import cocotb
from cocotb.triggers import RisingEdge
from fifo_env import Env, pressure, traffic


@cocotb.test()
async def converge(dut):
    how, n = os.environ["HOW"], int(os.environ["N"])
    env, points = Env(dut), []

    async def watch():
        while True:
            await RisingEdge(dut.clk)
            covered = sum(1 for b in env.cov.bins if env.cov.hits[b])
            if not points or covered > points[-1][1]:
                points.append((env.sb.matched, covered))

    cocotb.start_soon(watch())
    writes, reads = {"base": (traffic(n), traffic(n)), "corner": (traffic(n, corner=True), traffic(n)), "pressure": (pressure(n, 0), pressure(n, 1)),
                     "closing": (closing.writes(env, n), closing.reads(env, n))}[how]
    await env.run(writes, reads, n)
    Path(os.environ["OUT"]).write_text(json.dumps(points), encoding="utf-8")
