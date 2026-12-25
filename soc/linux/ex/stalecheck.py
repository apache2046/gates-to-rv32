"""练习 stalecheck：从一段执行记录里，找出“改写以后还没有 fence.i 就被执行”的指令。

find_stale(steps) 的参数是一串 Step，按执行的先后排好：
    step.pc       这条指令的地址
    step.insn     机器码。最低两位是 11 的占 4 个字节，否则占 2 个字节
    step.store    它往内存里写了什么：(地址, 几个字节)；没有写就是 None
返回一个列表：有问题的指令是第几条（steps 的下标），从小到大。

只要这条指令占的字节里，有一个是上一次 fence.i（机器码 0x0000100f）之后写过的，就算有问题。
"""


def find_stale(steps):
    return []
