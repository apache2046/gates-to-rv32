"""每个点管多宽：图省事，直接取它右边那一格的宽度。"""


def halves(h):
    return h + [h[-1]]
