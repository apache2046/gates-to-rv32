"""练习 slack：给出一条路的各个时间，算出建立时间和保持时间的 slack。"""


def slack(T, tcq, su, hold, slow, fast, skew=0.0, unc=0.0, cycles=1, back=0):
    """返回一对数：(建立时间的 slack, 保持时间的 slack)，单位都是 ns。

    T       时钟周期
    tcq     起点触发器的时钟到输出
    su      终点触发器的建立时间
    hold    终点触发器的保持时间，可能是负的
    slow    两只触发器之间最慢的逻辑
    fast    两只触发器之间最快的逻辑
    skew    终点的时钟比起点晚到多少
    unc     不确定度：两种检查都要留出这么多
    cycles  set_multicycle_path cycles -setup：给它几个周期
    back    set_multicycle_path back -hold：保持时间往回搬几个周期
    """
    setup_slack = T - (tcq + slow + su)          # 还没有算 skew、不确定度和多周期
    hold_slack = tcq + fast - hold
    return setup_slack, hold_slack
