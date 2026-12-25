"""参考答案：会合并的写缓冲。

写穿的 cache，每个 store 都要用一次总线。写缓冲可以把同一行的几个 store 并在一起，一次送走。

规矩（要一模一样，检查会逐个比对）：
  · 缓冲有 depth 项，每项装一行（line 字节）；addrs 是依次来的 store 的地址
  · 这个 store 的那一行已经在缓冲里：并进去，不占新的项，次序不变
  · 不在：缓冲满了，就先把最早进来的那一项送上总线（算一次），再把新的一项放在最后
  · 全部来完以后，剩下的每一项各送一次
返回总线上一共送了几次。
"""


def requests(addrs, line, depth):
    buffer, sent = [], 0
    for addr in addrs:
        block = addr // line
        if block in buffer:                     # 同一行的已经在等着，搭上它
            continue
        if len(buffer) == depth:
            buffer.pop(0)
            sent += 1
        buffer.append(block)
    return sent + len(buffer)
