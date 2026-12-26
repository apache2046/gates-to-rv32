# 单元高和鳍、片的栅宽


def fins(high, pitch):
    return max(0, round((high / pitch - 3) / 2))


def fin_width(high, pitch, tall, thick):
    return fins(high, pitch) * (2 * tall + thick)


def sheet_width(high, gap, edge, layers, thick):
    wide = (high - gap - 2 * edge) / 2
    return layers * 2 * (wide + thick) if wide > 0 else 0
