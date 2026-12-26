"""稳压器没有限流：要多少就送多少。电容充得又快又好，可是真的稳压器做不到。"""
INTO = [("startup", "push")]


def push(want, have, spec, c, load):
    return max(0.0, (want - have) * c / 0.2e-6 + load)
