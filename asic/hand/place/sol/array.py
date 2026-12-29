"""参考答案。"""


def place():
    at = {}
    for w in range(8, 16):
        row = w - 8
        for k in range(2):
            left = 58 * k + 1
            for j in range(4):                     # 段里从左数第几位
                b = 31 - 4 * k - j
                # 后两位要让出中间那个第二级
                x = left + 13 * j + (5 if j >= 2 else 0)
                at[f"q_w{w}_b{b}"] = (row, x, 1)
                at[f"n_w{w}_b{b}"] = (row, x + 4, 0)
                at[f"r1_b{b}_p{w % 2}_k{w // 2 + 1}"] = (row, x + 8, 1)
            j, p = row // 2, row % 2               # 八行正好放下 4 位 × 2 口
            at[f"r2_b{31 - 4 * k - j}_p{p}_k2"] = (row, left + 26, 0)
    return at
