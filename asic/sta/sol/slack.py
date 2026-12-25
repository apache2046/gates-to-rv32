"""练习 slack 的参考答案。"""


def slack(T, tcq, su, hold, slow, fast, skew=0.0, unc=0.0, cycles=1, back=0):
    """返回一对数：(建立时间的 slack, 保持时间的 slack)，单位都是 ns。"""
    # 建立时间：第 cycles 个捕获沿，终点的时钟晚到 skew，再留出不确定度和建立时间
    required = cycles * T + skew - unc - su
    arrival = tcq + slow
    # 保持时间：建立时间那个沿往前数一个，再往回搬 back 个；不确定度加在要求上
    earliest = (cycles - 1 - back) * T + skew + unc + hold
    return required - arrival, tcq + fast - earliest
