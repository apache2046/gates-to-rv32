"""练习 packet 的参考答案"""


class BadPacket(Exception):
    """校验不对"""


async def send_packet(env, payload):
    for b in (len(payload), *payload, sum(payload) & 0xFF):
        await env.source.todo.put((0, b))


async def recv_packet(env):
    n = await env.take()
    payload = bytes([await env.take() for _ in range(n)])
    if await env.take() != sum(payload) & 0xFF:
        raise BadPacket(f"长度 {n} 的包校验不对")
    return payload
