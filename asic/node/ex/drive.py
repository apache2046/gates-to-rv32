# 练习：单元越压越矮，鳍和片各剩多少栅宽？把三个函数写完。长度都是 nm。
#
# 单元里从上到下：电源线、P 管、N 和 P 之间的空隙、N 管、地线。


def fins(high, pitch):
    """单元高 high，鳍距 pitch：每只管子放得下几片鳍。
    N 和 P 之间要空出两个鳍的位置，上下两条边各空半个；
    剩下的位置 N 和 P 平分，不够一片就不算。"""
    return 0


def fin_width(high, pitch, tall, thick):
    """一只管子的栅宽。每片鳍高 tall、厚 thick，左右两面和顶面都是沟道。"""
    return 0


def sheet_width(high, gap, edge, layers, thick):
    """一只管子的栅宽，换成片来做。N 和 P 之间空 gap，上下边各空 edge，
    剩下的高度 N 和 P 平分，全部用来放片，想多宽就多宽；
    叠 layers 层，每层厚 thick，四面都被栅极裹住。放不下时返回 0。"""
    return 0
