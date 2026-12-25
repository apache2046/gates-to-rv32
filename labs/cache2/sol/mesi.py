"""参考答案：MESI 的状态表。

每个 cache 里的一行是 I、S、E、M 四种状态之一。写两个函数：

me(state, op, others)   自己的处理器要用这一行。op 是 "read" 或 "write"；others 为 True 表示别的 cache 里也有
                        返回（新状态，总线上发什么）。总线上可以发：
                        None 不用总线   "RD" 读一行   "RDX" 读一行，并要别人作废   "UPG" 自己已经有了，只要别人作废
listen(state, bus)      听见别人在总线上发了 bus（"RD"、"RDX" 或 "UPG"）
                        返回（新状态，要不要把自己那份拿出来）。自己那份比内存新的时候才要拿
"""


def me(state, op, others):
    if op == "read":
        if state != "I":
            return state, None                  # 有就行
        return ("S" if others else "E"), "RD"   # 没有别人，就记下“只有我有”
    if state in ("M", "E"):
        return "M", None                        # 只有我有：悄悄改掉，不用告诉谁
    if state == "S":
        return "M", "UPG"                       # 有，但别人也可能有：请别人作废
    return "M", "RDX"


def listen(state, bus):
    if state == "I":
        return "I", False
    return ("S" if bus == "RD" else "I"), state == "M"
