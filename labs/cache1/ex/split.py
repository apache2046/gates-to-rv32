"""练习：把一个地址拆成 tag、index、offset。

size 是 cache 的总容量（字节，不算 tag），line 是一行几个字节，ways 是每组几行，都是 2 的幂。
例如 1 KB、每行 16 字节、直接映射：0x8000_0214 → tag 0x20_0000，index 33，offset 4。
"""


def split(addr, size, line, ways):
    sets = size // line // ways                 # 一共几组
    offset = addr % line                        # 对的：行内第几个字节
    index = addr % sets                         # 不对：组号由哪几位决定？
    tag = addr // size                          # 不对：同一组里，靠剩下的哪些位区分？
    return tag, index, offset
