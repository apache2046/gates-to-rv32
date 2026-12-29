"""参考答案：把每个单元占的每一格都登记下来，谁来晚了谁就是重叠。"""


def wrong(rows, sites, taps, width, at):
    used = {t: "阱接触" for t in taps}
    for c, w in width.items():
        if c not in at:
            return f"{c} 没有摆"
        r, s = at[c]
        if r != int(r) or s != int(s):
            return f"{c} 没有对齐格子"
        # 右边要看最后一格，不是起点
        if not (0 <= r < rows and 0 <= s and s + w <= sites):
            return f"{c} 出界了"
        for x in range(int(s), int(s) + w):
            if (r, x) in used:
                return f"{c} 压着{used[r, x]}"
            used[r, x] = c
    return None
