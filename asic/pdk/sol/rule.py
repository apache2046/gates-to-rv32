"""给自己的检查器加两条规则。

L 是 {层名: 一张黑白图}，有 poly、diff、licon、npc 等。图的运算在 plane.py 开头：
    a & b   a | b   a - b        都有、有一个就算、只有 a 有
    a.grow(d)                    四面各长出 d µm
返回一张图：犯规的地方是 1，没有犯规就是全空的。可以看 mini.py 里的 apart 和 inside。
"""


def gate_contact(L, v):
    """licon.11：源漏上的接触孔，离沟道至少 v。
    沟道是有源区和多晶硅重叠的地方。落在多晶硅上的接触孔不算（它是栅极自己的）。"""
    return (L["licon"] - L["poly"]).grow(v) & L["diff"] & L["poly"]


def npc_over(L, v):
    """licon.15：落在多晶硅上的接触孔，npc 要在四面都多出 v。"""
    return (L["licon"] & L["poly"]).grow(v) - L["npc"]
