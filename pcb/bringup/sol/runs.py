"""时好时坏的毛病，修完以后要连着好几次才算数？"""


def fooled(p, n):
    """没有修好的板子，每次开机有 p 的机会坏。连开 n 次一次也没有坏，机会是多少？"""
    return (1 - p) ** n


def enough(p, doubt):
    """要连着好几次，没有修好的板子混过去的机会才会不超过 doubt？返回最小的整数。"""
    n = 0
    while fooled(p, n) > doubt:
        n += 1
    return n
