"""练习：量一量计数器的线。

tools/gds_read.py 已经把 DEF 读成了对象，你只要算长度。坐标的单位是 nm。
改下面两个函数，然后运行 make grade-wirelen。要先有版图：make gds D=counter。
"""


def length(segs):
    """一根线真的走了多少 nm。segs 是它走过的每一段：
        s.x0, s.y0, s.x1, s.y1    两头的坐标，一段不是横的就是竖的
        s.via                     不是空字符串，就说明这是一个通孔，没有长度
        s.w                       等于 -1 时是贴在旁边的一小块补丁，也不算长度"""
    return 0


def half(points):
    """半周长。points 是这根线连着的引脚：[(x, y), (x, y), …]"""
    return 0
