"""练习 nldm：自己写“查延迟表”的函数，和时序工具做的是同一件事。

slews   输入转换时间的坐标，从小到大，例如 [0.01, 0.02, 0.05]
loads   输出负载的坐标，从小到大
table   table[i][j] 是输入转换时间为 slews[i]、负载为 loads[j] 时的延迟
返回    输入转换时间为 slew、负载为 load 时的延迟：先沿负载方向插值两次，再沿转换时间方向插值一次。
        点落在表的外面时，用最靠边的两格按同样的比例往外推。
"""


def delay(slews: list[float], loads: list[float], table: list[list[float]], slew: float, load: float) -> float:
    # 现在只是取了左上方最近的那一格，没有插值。把它改对
    i = max(k for k in range(len(slews)) if slews[k] <= slew or k == 0)
    j = max(k for k in range(len(loads)) if loads[k] <= load or k == 0)
    return table[i][j]
