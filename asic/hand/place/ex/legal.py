"""练习：给摆放写一个裁判。

wrong(rows, sites, taps, width, at) 返回 None 表示这种摆法合法，否则返回一句话，说出哪里不对。

    rows, sites    几行，每行几格
    taps           阱接触占着的格子，{(行, 格), …}，每个占一格
    width          {单元: 占几格}
    at             {单元: (行, 格)}，格是它最左边的那一格

合法的意思：每个单元都摆了；行号和格号是整数；整个单元都在界里；谁也不压着谁，也不压着阱接触。
"""


def wrong(rows, sites, taps, width, at):
    for c, w in width.items():
        r, s = at[c]
        if not (0 <= r < rows and 0 <= s < sites):
            return f"{c} 出界了"
    # 还差什么？
    return None
