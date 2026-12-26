"""练习 old：老式的钻孔文件不写小数点，还把一头的零省掉，文件里也不说用的是哪种写法。

两件事：先学会照一种写法读一个数，再把几种写法都试一遍，看哪一种说得通。
"""
from __future__ import annotations


def number(text: str, whole: int, frac: int, keep: str) -> float:
    """text 是一串数字，本来有 whole 位整数、frac 位小数，中间的小数点没有写。
    keep 是 "前"：前面的零都留着，后面的省了。整数 2 位、小数 4 位时，"01575" 是 01.5750，也就是 1.575。
    keep 是 "后"：后面的零都留着，前面的省了。"1575" 是 00.1575，也就是 0.1575。
    """
    raise NotImplementedError


def guess(hits: list[tuple[str, str]], pads: list[tuple[float, float]]) -> tuple[str, str]:
    """hits 是文件里的一串孔 [(x, y), …]，还是没有小数点的字符串；pads 是有孔的焊盘的位置，毫米。
    四种可能：英寸（整数 2 位、小数 4 位）或者公制（整数 3 位、小数 3 位），省掉的是后面的零或者前面的零。
    返回说得通的那一种：("INCH" 或 "METRIC", "前" 或 "后")。
    """
    raise NotImplementedError
