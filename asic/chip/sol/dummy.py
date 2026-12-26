"""参考答案 dummy：线缝有多宽就放多宽的块，先放高的，再用矮的补；
太满了就均匀地拿掉一些。"""
MIN, MAX, GAP = 1.00, 5.00, 0.42


def covered(boxes, size) -> float:
    return sum((c - a) * (d - b) for a, b, c, d in boxes) / size ** 2


def rows(wires, size):
    """一行一行地放。每一行先找出被线和已经放好的块挡住的地方，
    剩下的空当能放多宽就放多宽。"""
    out = []
    for high in (5.0, 2.5, 1.0):
        y = 0.0
        while y + high <= size:
            busy = sorted((a - GAP, c + GAP) for a, b, c, d in [*wires, *out]
                          if b - GAP < y + high and d + GAP > y)
            x = 0.0
            for a, c in [*busy, (size, size)]:     # 空当从 x 到 a
                while a - x >= MIN:
                    wide = min(MAX, a - x)
                    out.append((x, y, x + wide, y + high))
                    x += wide + GAP
                x = max(x, c)
            y += high + GAP
    return out


def fill(wires, size, goal=0.48):
    boxes = rows(wires, size)
    have, more = covered(wires, size), covered(boxes, size)
    share = min(1.0, (goal - have) / more)         # 要留下几成
    out, seen, kept = [], 0.0, 0.0
    for b in boxes:                                # 走到哪里，留下的都正好是这么多成，
        area = (b[2] - b[0]) * (b[3] - b[1])       # 拿掉的地方就是均匀的
        seen += area
        if kept + area <= share * seen + 1e-9 or share == 1.0:
            out.append(b)
            kept += area
    return out
