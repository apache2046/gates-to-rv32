"""教科书上用纸笔推出来的几条公式。仿真器不用它们，只拿它们来对答案。"""
from __future__ import annotations

from math import log, sqrt, tanh

from silicon import EG, EPS_OX, EPS_SI, Q, T0, mobility, ni, vt


def depletion(na: float, nd: float, bias=0.0, temp: float = T0, soft: bool = True) -> dict:
    """耗尽近似：结的两边各有一段“一个载流子也没有”，再往外处处中性，电场就是一个三角形。

    soft：真实的边缘不是一刀切，两边各要扣掉大约一个 kT/q。
    返回内建电势 vbi、总宽 w、P 侧和 N 侧的宽度 xp xn、电场的最大值 emax。
    """
    v = vt(temp)
    vbi = v * log(na * nd / ni(temp) ** 2)
    drop = max(0.0, vbi - bias - (2 * v if soft else 0.0))
    w = sqrt(2 * EPS_SI * drop / Q * (1 / na + 1 / nd))
    xp, xn = w * nd / (na + nd), w * na / (na + nd)
    return dict(vbi=vbi, w=w, xp=xp, xn=xn, emax=Q * na * xp / EPS_SI)


def breakdown(na: float, nd: float) -> float:
    """反着加多少伏，真的结会击穿：15 V x (1e17 / N)^0.6，掺得越淡越耐压（胡正明的教科书，4.5 节）。

    两边浓淡差得远时，N 就是淡的那一边。掺得很浓的结等不到那时候：电场到每厘米一百万伏，
    电子就直接穿过薄薄的耗尽层，叫隧穿。
    """
    n = na * nd / (na + nd)
    tunnel = EPS_SI * 1e6 ** 2 / (2 * Q * n) - depletion(na, nd)["vbi"]
    return max(0.0, min(15 * (1e17 / n) ** 0.6, tunnel))


def saturation(na: float, nd: float, lp: float, ln: float, bias=0.0, life=None, temp=T0) -> float:
    """理想二极管公式 J = J0 (exp(V / v) - 1) 里的 J0。

    少数载流子靠扩散走过中性区，走到另一头的接触；路越短、本来就越多，电流越大。
    """
    v, d, out = vt(temp), depletion(na, nd, bias, temp), 0.0
    for dope, kind, length in ((na, "n", lp - d["xp"]), (nd, "p", ln - d["xn"])):
        spread = v * mobility(dope, kind, temp)
        far = length
        if life is not None:                                # 半路就碰面消失了，走不到头
            far = sqrt(spread * life) * tanh(length / sqrt(spread * life))
        out += Q * ni(temp) ** 2 * spread / dope / far
    return out


def threshold(tox: float, na: float, vfb=None, vsb: float = 0.0, temp: float = T0) -> dict:
    """阈值电压：表面的电子追上衬底深处的空穴，就算开启。这时表面电势正好是 2 phif。

    返回阈值 vth、耗尽层最深处 wd、低于阈值时每小十倍要降多少伏 swing。
    """
    v, cox = vt(temp), EPS_OX / tox
    phif = v * log(na / ni(temp))
    flat = -(EG / 2 + phif) if vfb is None else vfb
    wd = sqrt(2 * EPS_SI * (2 * phif + vsb) / Q / na)
    return dict(phif=phif, wd=wd, vth=flat + 2 * phif + Q * na * wd / cox,
                swing=v * log(10) * (1 + EPS_SI / wd / cox))
