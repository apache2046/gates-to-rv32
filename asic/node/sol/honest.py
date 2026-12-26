# 参考答案：两把老尺子。
from math import sqrt


def half_pitch(metal_pitch):
    return metal_pitch / 2


def from_density(gate_pitch, metal_pitch):
    return 130 * sqrt(gate_pitch * metal_pitch / (460 * 280))
