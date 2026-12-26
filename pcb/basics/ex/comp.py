"""练习 comp：蚀刻会往旁边吃，线做出来总比图纸细。工厂的办法是先把图纸上的铜画胖一点，吃完刚好。"""
from __future__ import annotations

from bitmap import Bitmap
from etest import Copper
from factory import SIDEWAYS


def compensate(want: Bitmap, um: float, least: float = 0.10) -> Bitmap | None:
    """want 是图纸：想要铜的地方。um 是蚀刻的深度，微米。返回曝光用的图。
    两块不相连的铜都胖了一圈，中间的缝就窄了。窄到 least 毫米以下，药水冲不干净，这时返回 None：做不了。

    用得上的：want.grow(0.05) 每块铜往外胖 0.05 mm；Copper([want]).pieces() 数一数图上有几块不相连的铜。
    """
    raise NotImplementedError
