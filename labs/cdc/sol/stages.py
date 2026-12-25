"""练习 stages 的参考答案"""
import math


def stages(fc: float, fd: float, flop: dict, count: int, years: float, risk: float) -> int:
    tau, tw, tcq, tsu = flop["tau"], flop["tw"], flop["tcq"], flop["tsu"]
    seconds = years * 365.25 * 86400
    # 一次都不出错的可能性 e^(−seconds/MTBF) 要不小于 1 − risk，所以 MTBF 至少要这么长
    need = seconds / -math.log(1 - risk)
    hits = tw * 1e-12 * fc * 1e6 * fd * 1e6 * count         # 全芯片每秒撞进窗口多少次
    # e^(S/τ) / hits ≥ need，也就是 S ≥ τ · ln(need · hits)
    settle = tau * math.log(max(need * hits, 1.0))
    per_stage = 1e6 / fc - tcq - tsu                        # 每多一级，多出来的稳定时间
    return max(2, 1 + math.ceil(settle / per_stage))
