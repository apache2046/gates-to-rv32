"""练习 closing 的测试"""
import cocotb
from closing import reads, writes
from fifo_env import Env

N = 80


@cocotb.test()
async def closing_test(dut):
    env = Env(dut)
    await env.run(writes(env, N), reads(env, N), N)
    left = {f"{p}.{b}" for p, b in env.cov.bins if not env.cov.hits[p, b]} - {"in_out.blocked+idle"}
    assert not left, f"{N} 笔用完，还有 {len(left)} 个仓没碰到：{'、'.join(sorted(left))}"
