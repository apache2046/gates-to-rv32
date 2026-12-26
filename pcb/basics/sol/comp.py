"""练习 comp 的参考答案。"""
from __future__ import annotations

from bitmap import Bitmap
from etest import Copper
from factory import SIDEWAYS


def compensate(want: Bitmap, um: float, least: float = 0.10) -> Bitmap | None:
    fat = want.grow(um * SIDEWAYS / 1000)
    # 缝窄于 least：两边再各胖半个 least，就碰到一起，块数变少
    if Copper([fat.grow(least / 2)]).pieces() < Copper([want]).pieces():
        return None
    return fat
