"""装好的封装有几成是好的：先算发来的裸片里真正好的比例，再乘上装的时候不出错的机会，最后是 n 颗都得好。"""


def good_packages(n: int, y: float, cover: float, y_die: float) -> float:
    shipped = y + (1 - y) * (1 - cover)          # 放行的：全部好的，加上漏掉的坏的
    return (y / shipped * y_die) ** n
