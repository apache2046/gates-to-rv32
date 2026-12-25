"""练习 packet：在“一次一个字节”上面再搭一层，变成“一次一个数据包”。

约定：先发一个字节的长度（1 到 200），再发那么多字节的内容，最后发一个校验字节：内容全部加起来，取最低 8 位。
env.source.todo 是写入侧的队列，放进去 (间隔, 字节) 就会送出去；取数据要自己来：env.take() 返回读出的下一个字节。
"""


class BadPacket(Exception):
    """校验不对"""


async def send_packet(env, payload):
    """payload 是 bytes"""
    for b in payload:                              # 现在只发了内容，没有长度，也没有校验
        await env.source.todo.put((0, b))


async def recv_packet(env):
    """收一个包，返回它的内容（bytes）。校验不对就 raise BadPacket"""
    return bytes([await env.take()])
