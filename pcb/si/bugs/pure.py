"""弄坏的电容：当成课本里的理想电容，频率越高阻抗越低，一直低下去。"""
import math

import decap


def capacitor(name, link, f):
    c = decap.CAPS[name]
    return c["esr"] + 1 / (2j * math.pi * f * c["farad"])
