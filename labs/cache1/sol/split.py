"""参考答案：把一个地址拆成 tag、index、offset。"""


def split(addr, size, line, ways):
    sets = size // line // ways                 # 一共几组
    offset = addr % line                        # 最低的 log2(line) 位
    block = addr // line                        # 去掉它，剩下的是“第几行”
    index = block % sets                        # 再往上 log2(sets) 位
    tag = block // sets                         # 剩下的全是 tag
    return tag, index, offset
