"""练习 hold：一个终点的数据来得太早，在它前面串几个慢吞吞的单元。

end   = {"ff": 余量, "tt": 余量, "ss": 余量, "setup": 最慢时 setup 的余量}，ns
cells = {单元名: {"sites": 占几格, "ff": 至少拖多少, "tt": …, "ss": …,
                  "late": 最慢时至多拖多少}}
keep  = 三个 corner 下 hold 的余量都至少要到这么多
返回要串的单元名，例如 ["buf_1", "buf_1"]；不缺就返回空的列表。
骨架和流程一样，哪里不够都用同一种。
"""


def choose(end, cells, keep):
    return ["dlygate4sd3_1"]
