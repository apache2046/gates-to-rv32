"""几号板有什么毛病。看了就没有意思了：想知道答案，用 make bench 的 answer。

头几块是挑过的，由浅入深；后面的照号码随机抽一种，同一个号码永远是同一种。毛病只记它那句话的指纹（crc32），
板子重新布过、位号变了，对不上号的就随机抽。
"""
import random
import zlib

CHOSEN = {"count4": {1: 3523134242, 2: 2968904202, 3: 393328939, 4: 1575533375, 5: 4132955211, 6: 4059492845, 7: 761696061, 8: 2810122122, 9: 668716628, 10: 4109568351},
          "g1": {1: 2984610830, 2: 3028237964, 3: 3817197490, 4: 583036167, 5: 2013198013, 6: 4121714591, 7: 351404802, 8: 511682160, 9: 413072399, 10: 526168000}}


def mark(text):
    return zlib.crc32(text.encode("utf-8"))


def which(b, every, n):
    """第 n 号板：毛病在 every 里的序号。"""
    want = CHOSEN[b.name].get(n)
    found = next((k for k, f in enumerate(every) if mark(f["say"]) == want), None)
    return random.Random(1000 * n + 7).randrange(len(every)) if found is None else found
