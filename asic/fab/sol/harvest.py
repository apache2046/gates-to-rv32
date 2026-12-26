"""参考答案：同一个核挨了几下都只算坏一个核，所以数的是“坏了哪几个核”，不是“有几个缺陷”。"""


def sellable(spots) -> bool:
    if any(y >= 16 for _, y in spots):
        return False
    return len({(int(x // 5), int(y // 8)) for x, y in spots}) <= 1
