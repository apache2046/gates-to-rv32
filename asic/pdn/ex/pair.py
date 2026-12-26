"""练习 pair：报告是绿的，算上反向的邻居之后，哪几根线会变红。

rows 里每一行是一对挨着走的线（data/rv32_pairs.csv，慢工艺角，时钟周期 20 ns）：
    victim, neighbour                        受害的线，它旁边的线
    couple_fF                                两根线之间的电容
    ps_per_fF                                受害一方的驱动单元，每多 1 fF 慢几皮秒
    victim_from_ns, victim_to_ns             受害的线最早、最晚什么时候可能在动
    neighbour_from_ns, neighbour_to_ns       旁边的线最早、最晚什么时候可能在动
    slack_ns                                 受害的线现在的余量。报告里耦合电容已经算过一次，按“邻居不动”
"""


def broken(rows: list[dict], tighter: float) -> list[tuple[str, str, float]]:
    """时钟周期收紧 tighter 纳秒，每根线的余量都少这么多。返回本来还是正的、算上邻居就变成负的那些线，
    每根写成（受害的线，影响最大的邻居，新的余量），最糟的排在最前面。

    两边可能同时动（时间段有重叠，碰到一个点也算）的邻居，按最坏的反向动算：耦合电容再多算一次。一根线有好几个这样的邻居，加在一起。
    """
    # 要补的部分
    return []
