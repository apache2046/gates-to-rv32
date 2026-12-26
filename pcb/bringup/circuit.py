"""直流电路求解器：流进每个节点的电流等于流出的电流，由此求出每个节点的电压。

一种元件只要会回答：两头差 v 伏，流过多少安；v 再大一点，电流多多少（斜率）。电流和电压不成正比的，像二极管、
限流的电源，用牛顿法：把弯的线看成直的，解一次方程，挪过去，照新的斜率再解，直到电流都平衡。
"""
import math

VT = 0.02585                                      # 27 °C 时的 kT/q，伏

# 二极管：(Is, 发射系数 n, 里面的电阻)。I = Is · (exp(V / n·VT) − 1)，再加上电阻上的压降
DIODES = {"si": (1e-14, 1.0, 3.0),                # 芯片引脚旁边的保护管：1 mA 时约 0.65 V
          "big": (1e-12, 1.0, 0.2),               # 整颗芯片的地到电源：平时反着，电源接反了才通
          "body": (4e-14, 1.0, 0.3),              # 场效应管自带的那一只（BSS138 手册图 9：1 mA 时 0.62 V）
          "green": (1e-19, 1.96, 5.0),            # 黄绿灯 19-217/G7C：20 mA 时约 2.1 V，2 mA 时约 1.9 V
          "red": (1e-19, 1.96, 5.0),              # 三色灯 XL-5050RGBC，第 4 页：20 mA 时 1.9 – 2.3 V
          "blue": (1e-27, 1.96, 5.0)}             # 三色灯的绿和蓝，同一页：2.8 – 3.4 V


class Ohm:
    """电阻，两头 a、b。"""
    def __init__(self, a, b, ohms):
        self.a, self.b, self.g = a, b, 1 / ohms

    def flow(self, v):
        return self.g * v, self.g


class Diode:
    """从 a 到 b 才导电。给定 v，先求出电流：小电流听指数的，大电流听电阻的。"""
    def __init__(self, a, b, kind="si"):
        self.a, self.b = a, b
        self.isat, n, self.r = DIODES[kind]
        self.nvt = n * VT

    def flow(self, v):
        if v <= 0:
            return self.isat * (math.exp(max(v / self.nvt, -60)) - 1), self.isat / self.nvt
        # 解 v = nVT · ln(i / Is + 1) + i · r。左边减右边随 i 单调，从大的一头用牛顿法，几步就到
        i = min(v / self.r, self.isat * math.exp(min(v / self.nvt, 80)))
        for _ in range(60):
            miss = v - self.nvt * math.log(i / self.isat + 1) - i * self.r
            step = miss / (self.nvt / (i + self.isat) + self.r)
            i = max(i + step, i / 10)
            if abs(step) <= 1e-13 + 1e-10 * i:
                break
        return i, 1 / (self.nvt / (i + self.isat) + self.r)


class Supply:
    """电源：正极 a，负极 b。写了 limit，电流到了那么多，电压就往下掉：万用表的电阻挡就是这样的一只小电源。"""
    def __init__(self, a, b, volts, limit=1e9, r=0.02):
        self.a, self.b, self.volts, self.limit, self.g = a, b, volts, limit, 1 / r

    def flow(self, v):                            # 电流从正极流出去，所以是负的
        i = (self.volts - v) * self.g
        return (-self.limit, 0.0) if i > self.limit else (-i, self.g)


class Load:
    """一颗芯片自己用的电：电压过了 v0 才开始，到 v1 时是 amps，再高接着按比例长。"""
    def __init__(self, a, b, amps, v0, v1):
        self.a, self.b, self.v0, self.g = a, b, v0, amps / (v1 - v0)

    def flow(self, v):
        return (self.g * (v - self.v0), self.g) if v > self.v0 else (0.0, 0.0)


class Law:
    """电流从第一个节点走到第二个，多少由好几个节点的电压一起决定：晶体管、稳压器、芯片的输出。
    斜率用试的：把每个电压抬高一点点，看电流变了多少。"""
    def __init__(self, law, *nodes):
        self.law, self.nodes, self.a, self.b = law, nodes, nodes[0], nodes[1]

    def stamp(self, v, out, rows):
        at, (a, b) = [v[k] for k in self.nodes], self.nodes[:2]
        i = self.law(*at)
        out[a] += i
        out[b] -= i
        for j, k in enumerate(self.nodes):
            was, at[j] = at[j], at[j] + 1e-8
            g = (self.law(*at) - i) / 1e-8
            at[j] = was
            if g:
                rows[a][k] = rows[a].get(k, 0.0) + g
                rows[b][k] = rows[b].get(k, 0.0) - g


def ramp(v, lo, hi):
    """v 到 lo 是 0，到 hi 是 1，中间一条 S 形的线，两头没有拐角（有拐角，牛顿法会在那里来回跳）。"""
    x = min(max((v - lo) / (hi - lo), 0.0), 1.0)
    return x * x * (3 - 2 * x)


def above(x):
    """x 是正的就是 x，是负的就是 0，拐弯的地方磨圆一点点（0.1 mA 以内）。"""
    return (x + math.sqrt(x * x + 1e-8)) / 2


# ---- 几条“定律” --------------------------------------------------------------------------------
def regulator(volts, limit, drop):
    """线性稳压器：输入 -> 输出。够到要的电压为止；输入不够高，就跟着输入；电流不许超过上限。
    输入、使能脚都过了 1.3 V 左右才开工（两份手册第 5 页的 VUVLO）。"""
    return lambda vin, vout, gnd, en: (above(min((volts - vout + gnd) * 20, (vin - vout) / drop, limit))
                                       * ramp(min(vin, en) - gnd, 1.2, 1.4))


def switch(ohms):
    """负载开关：输入 -> 输出，ON 脚过了 1.0 V 才算接通。"""
    return lambda vin, vout, on, gnd: (vin - vout) / ohms * ramp(on - gnd, 0.35, 1.0)


def fet(k, vth, ohms):
    """N 沟道场效应管：漏极 -> 源极。栅极比源极高出 vth 才通；ohms 是全开的时候剩下的电阻。"""
    def law(d, s, g):
        if d < s:                                 # 两头是对称的：谁低谁当源极
            return -law(s, d, g)
        up, v = max(g - s - vth, 0.0), d - s
        i = k * (up * v - v * v / 2) if v < up else k * up * up / 2
        return i / (1 + i * ohms / v) if v > 0 else 0.0
    return law


def push(ohms, low):
    """芯片的输出推高：电源 -> 引脚。芯片的电源低于 low，就没有力气了。"""
    return lambda vcc, pin, gnd: (vcc - pin) / ohms * ramp(vcc - gnd, low, low + 0.5)


def pull(ohms, low):
    """拉低：引脚 -> 地。"""
    return lambda pin, gnd, vcc: (pin - gnd) / ohms * ramp(vcc - gnd, low, low + 0.5)


def middle(ohms, low):
    """一半时间高、一半时间低的时钟，直流表看到的平均值：电源 -> 引脚。"""
    return lambda vcc, pin, gnd: ((vcc + gnd) / 2 - pin) / ohms * ramp(vcc - gnd, low, low + 0.5)


# ---- 解方程 ------------------------------------------------------------------------------------
def plan(rows):
    """先消谁、后消谁：每次挑牵连最少的那个未知数，方程才不会越消越密。只看谁和谁相连，不看数。"""
    near = [set(r) - {i} for i, r in enumerate(rows)]
    for i, s in enumerate(near):
        for j in s:
            near[j].add(i)
    left, order = set(range(len(rows))), []
    while left:
        k = min(left, key=lambda i: (len(near[i]), i))
        left.remove(k)
        order.append(k)
        for i in near[k]:
            near[i] |= near[k]
            near[i] -= {i, k}
    return order


def eliminate(rows, rhs, order):
    """解一组线性方程（高斯消去）。rows[i] 是一个字典，只记不是 0 的系数。"""
    cols = [set() for _ in rows]
    for i, r in enumerate(rows):
        for j in r:
            cols[j].add(i)
    for k in order:
        rk = rows[k]
        p = rk[k]
        rest = [(j, g) for j, g in rk.items() if j != k]
        for j, _ in rest:
            cols[j].discard(k)
        for i in cols[k]:
            if i != k:
                ri = rows[i]
                f = ri.pop(k) / p
                rhs[i] -= f * rhs[k]
                for j, g in rest:
                    if j in ri:
                        ri[j] -= f * g
                    else:
                        ri[j] = -f * g
                        cols[j].add(i)
    x = [0.0] * len(rows)
    for k in reversed(order):
        x[k] = (rhs[k] - sum(g * x[j] for j, g in rows[k].items() if j != k)) / rows[k][k]
    return x


def balance(n, parts, v, leak):
    """每个节点流出去的电流一共多少，和它们随电压变化的斜率。0 号节点是参考点，电压定死是 0。"""
    out, rows = [leak * u for u in v], [{i: leak} for i in range(n)]
    for e in parts:
        if isinstance(e, Law):
            e.stamp(v, out, rows)
            continue
        a, b = e.a, e.b
        if a == b:
            continue
        i, g = e.flow(v[a] - v[b])
        out[a] += i
        out[b] -= i
        ra, rb = rows[a], rows[b]
        ra[a] += g
        rb[b] += g
        ra[b] = ra.get(b, 0.0) - g
        rb[a] = rb.get(a, 0.0) - g
    out[0] = v[0]
    rows[0] = {0: 1.0}
    return out, rows


def solve(n, parts, start=None, leak=1e-7, order=None):
    """返回每个节点的电压。leak 是每个节点到地的一点漏电：1e-7 S 就是 10 MΩ，一只电压表。

    照斜率算出每个节点该挪多少，沿着这个方向走，走过了头就退回来一些。多半几步就到；起点太远会失败，换个近的起点再来。
    """
    v = list(start) if start else [0.0] * n
    out, rows = balance(n, parts, v, leak)
    order = order or plan(rows)
    for _ in range(150):
        size = max(map(abs, out))
        if size < 1e-10:
            return v
        move = eliminate(rows, [-x for x in out], order)
        most, down = max(map(abs, move)), sum(a * d for a, d in zip(out, move))
        if most < 1e-11:
            return v
        share = min(1.0, 4.0 / most)                                         # 一步最多挪 4 V
        for _ in range(12):
            trial = [a + share * d for a, d in zip(v, move)]
            new, new_rows = balance(n, parts, trial, leak)
            slope = sum(a * d for a, d in zip(new, move))                    # 还是负的：没有走过头
            if down < 0 and slope <= -0.5 * down or max(map(abs, new)) < size * (1 - 0.1 * share):
                break
            share *= min(max(down / (down - slope), 0.1), 0.6) if down < 0 else 0.1
        else:
            break
        v, out, rows = trial, new, new_rows
    raise ArithmeticError(f"没有收敛，最大的不平衡还有 {size:.1e} A")
