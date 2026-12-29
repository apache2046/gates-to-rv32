"""给练习 rem7 用的两个帮手：综合，打磨。"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import polish as Q  # noqa: E402
import toolside as T  # noqa: E402

SCRIPTS = ["area", "dch_map_a", "map_a", "amap_dch", "nf_big", "nf_mfs", "emap", "syn3", "asis_twice", "asis_dc2_emap"]          # 后两份照你写的结构只挑单元


def tries(top: str, file, params: dict | None = None) -> list[dict]:
    """省面积的十份脚本，配上紧的和松的目标，两种前端：六十次综合。"""
    f = Path(file).resolve()
    return T.sweep(f"ex_{f.parent.name}_{f.stem}", str(f.relative_to(C.ROOT)), top, targets=(700, 2500, 100000), scripts=SCRIPTS, params=params)


def synth(top: str, file) -> dict:
    return min(tries(top, file), key=lambda r: (r["area"], r["delay"]))["net"]


def polish(m: dict, target: float = 0, count: int = 600, seed: int = 1) -> dict:
    """target 是不能超过的延迟（ps），0 表示只看面积。做完会证明和原来等价。"""
    return Q.blocks(m, target, 0.4 if target else 0.0, count, 3000, seed, leaves=9, nodes=30)
