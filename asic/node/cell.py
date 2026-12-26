#!/usr/bin/env python3
"""一个单元多大，由两个数决定：宽是几个栅距，高是几条走线。

    make cell                                     用两三个尺寸算出“每平方毫米多少晶体管”，和四个公布的数比
    make cell-try GATE=54 HIGH=270 [BREAK=2]      自己定一个单元，看面积、密度、放得下几片鳍
    make cell-tracks                              ASAP7 的规则不变，只把单元压矮，会怎样

报纸上的“每平方毫米一亿个晶体管”不是数出来的，是按一条公式算的：
    密度 = 0.6 × 二输入与非门的管子数 / 它的面积 + 0.4 × 扫描触发器的管子数 / 它的面积
与非门有 4 只管子，宽 3 个栅距；扫描触发器宽 19 个栅距。相邻单元之间要留两个假栅极的工艺，每个单元再宽 1 个栅距。
扫描触发器按几只管子算，各家不一样：按 36 只和 32 只算，正好分别对上下面两家网站给出的数（这两个数是我们试出来的，网站上没有写）。
"""
from __future__ import annotations

import sys

from tab import table

# 谁算的, 工艺, 栅距, 单元高, 单元之间留几个假栅极, 扫描触发器按几只管子, 公布的密度（百万每平方毫米）
PUBLISHED = [("SemiWiki", "TSMC N7", 54, 240, 2, 36, 101.85), ("SemiWiki", "TSMC N5（2019 年估）", 50, 168, 1, 36, 185.46),
             ("SemiAnalysis", "TSMC N6", 57, 240, 1, 32, 107.7), ("SemiAnalysis", "SMIC N+3", 57, 228, 1, 32, 113.4)]


def widths(gap: int = 1) -> tuple[int, int]:
    """(与非门, 扫描触发器) 各宽几个栅距。gap：单元之间留几个假栅极。"""
    return 3 + gap - 1, 19 + gap - 1


def density(gate: float, high: float, gap: int = 1, flop: int = 32) -> float:
    """每平方毫米多少百万只晶体管。gate：栅距，high：单元高，都是纳米。"""
    nand, scan = widths(gap)
    per_nm2 = 0.6 * 4 / (nand * gate * high) + 0.4 * flop / (scan * gate * high)
    return per_nm2 * 1e12 / 1e6


# 工艺, 单元高, 鳍距, 每只管子几片鳍：都是公布的或者拆开量到的，用来检查下面那条规则
SEEN = [("Intel 10 nm", 272, 34, 2), ("TSMC N6", 240, 34, 2), ("SMIC N+3", 228, 32, 2),
        ("ASAP7", 270, 27, 3), ("路线图 2024", 160, 24, 1)]


def fins(high: float, pitch: float) -> int:
    """每只管子放得下几片鳍：N 和 P 之间空两个位置，上下两条边各空半个，剩下的对半分，不够一片不算。"""
    return max(0, int((high / pitch - 3) / 2 + 1e-9))


def show() -> None:
    rows = [[who, name, gate, high, gap, f"{density(gate, high, gap, flop):.2f}", f"{want:g}"] for who, name, gate, high, gap, flop, want in PUBLISHED]
    print("每平方毫米多少百万只晶体管")
    print(table(["谁给的", "工艺", "栅距 nm", "单元高 nm", "假栅极", "公式算的", "公布的"], rows, left=2))
    two, one = density(54, 240, 2, 36), density(54, 240, 1, 36)
    print(f"第一行的假栅极从两条改成一条，别的都不动：{one:.2f}，多 {100 * (one / two - 1):.0f}%")
    guess, real = density(50, 168, 1, 36), density(51, 210, 1, 36)
    print(f"第二行用的是估的尺寸。后来查明 N5 是 51 × 210，同样的算法只有 {real:.2f}，少 {100 * (1 - real / guess):.0f}%")


def show_try(gate: float, high: float, gap: int) -> None:
    nand, _ = widths(gap)
    area = nand * gate * high / 1e6
    print(f"栅距 {gate:g} nm，单元高 {high:g} nm，单元之间 {gap} 个假栅极")
    print(f"二输入与非门：{nand} × {gate:g} × {high:g} nm = {area:.4f} µm²，是 SKY130 的 1/{3 * 460 * 2720 / 1e6 / area:.0f}")
    print(f"每平方毫米 {density(gate, high, gap):.0f} 百万只晶体管")


def show_tracks() -> None:
    rows = []
    for tracks in (9, 7.5, 7, 6.5, 6, 5.5, 5):
        high = tracks * 36
        n = fins(high, 27)
        rows.append([f"{tracks:g}", f"{high:g}", n, f"{4 * 54 * high / 1e6:.4f}", f"{4 * 54 * high / (4 * 54 * 270):.2f}", f"{n / 3:.2f}"])
    print("栅距 54、走线间距 36、鳍距 27 nm 都不变（ASAP7 的规则，预测工艺）")
    print(table(["几条走线高", "单元高 nm", "每管几片鳍", "与非门 µm²", "面积", "一个门能给的电流"], rows, left=0))
    print("后两列以 7.5 条走线的单元为 1")


def main(argv: list[str]) -> int:
    if not argv:
        show()
    elif argv[0] == "tracks":
        show_tracks()
    elif argv[0] == "try" and len(argv) >= 3:
        show_try(float(argv[1]), float(argv[2]), int(argv[3]) if len(argv) > 3 else 1)
    else:
        sys.exit(__doc__.split("\n\n报纸")[0])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
