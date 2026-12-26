"""挑下一表的时候只看最大的一堆有多大：挑最大的那一堆越大越好。"""
INTO = [("halve", "bits")]


def bits(sizes):
    return max(sizes) / sum(sizes) if len(sizes) > 1 else 0.0
