"""练习：MESI 的状态表。

每个 cache 里的一行是 I、S、E、M 四种状态之一。写两个函数：

me(state, op, others)   自己的处理器要用这一行。op 是 "read" 或 "write"；others 为 True 表示别的 cache 里也有
                        返回（新状态，总线上发什么）。总线上可以发：
                        None 不用总线   "RD" 读一行   "RDX" 读一行，并要别人作废   "UPG" 自己已经有了，只要别人作废
listen(state, bus)      听见别人在总线上发了 bus（"RD"、"RDX" 或 "UPG"）
                        返回（新状态，要不要把自己那份拿出来）。自己那份比内存新的时候才要拿

下面这一版只有 I 和 M 两种状态：读也好写也好，都先把别人赶走。读到的值是对的，可是两边都只读的时候，一行来回搬个不停。
"""


def me(state, op, others):
    if state == "M":
        return "M", None
    return "M", "RDX"


def listen(state, bus):
    return "I", state == "M"
