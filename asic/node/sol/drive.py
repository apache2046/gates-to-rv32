# 参考答案：鳍只能按整片数，片可以连续地变窄。


def fins(high, pitch):
    places = high / pitch - 3                      # 中间两个，上下两条边各半个，都不能放
    return max(0, int(places / 2 + 1e-9))          # 不够一片就不算；1e-9 防舍入误差


def fin_width(high, pitch, tall, thick):
    return fins(high, pitch) * (2 * tall + thick)


def sheet_width(high, gap, edge, layers, thick):
    wide = (high - gap - 2 * edge) / 2
    return layers * 2 * (wide + thick) if wide > 0 else 0
