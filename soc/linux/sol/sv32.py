"""练习 sv32 的参考答案。步骤的次序和特权架构规范 “Sv32 地址转换” 那一节相同。"""
V, R, W, X, U, A, D = 1, 2, 4, 8, 16, 64, 128


class PageFault(Exception):
    pass


def translate(read, root, va, access, user):
    table = root * 4096
    for level in (1, 0):                    # 第一级用 va 的最高 10 位，第二级用中间 10 位
        index = va >> (12 + 10 * level) & 0x3FF
        pte = read(table + 4 * index)
        if not pte & V or (pte & W and not pte & R):
            raise PageFault("这一项无效")
        if pte & (R | X):
            break                           # 是叶子：后面就是要找的页
        table = (pte >> 10) * 4096          # 不是叶子：去下一级
    else:
        raise PageFault("第二级还不是叶子")
    if bool(pte & U) != user:
        raise PageFault("U 位不对：用户碰内核的页，或者内核碰用户的页")
    if not pte & {"r": R, "w": W, "x": X}[access]:
        raise PageFault("没有这种权限")
    ppn = pte >> 10
    if level == 1 and ppn & 0x3FF:
        raise PageFault("大页没有对齐")
    if not pte & A or (access == "w" and not pte & D):
        raise PageFault("A 或 D 是 0")
    size = 12 + 10 * level                  # 4 KiB 或 4 MiB
    return ppn * 4096 | va & ((1 << size) - 1)
