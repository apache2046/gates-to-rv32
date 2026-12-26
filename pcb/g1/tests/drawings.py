#!/usr/bin/env python3
"""插座的孔对不对：送去工厂的钻孔文件，和厂家图纸上的数，一个一个对。不需要 KiCad。

封装画错、选成样子相近的另一种、离板边远了一点，在屏幕上都看不出来，板子做好才知道。这块板就错过两次：
VGA 插座，KiCad 的封装三排孔相隔 1.90，我们买的这一种是 1.98；声音插座，定位柱要 1.00 的孔，KiCad 打 1.60。

    drawings.py            对 out/ 里的钻孔文件
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
WIDE, HIGH = 90.0, 70.0                                # 板子，毫米
NEAR, BIT = 0.05, 0.06                                 # 位置、孔径最多差多少：图纸自己的公差就是 0.05


def vga(rows: float = 1.98, edge: float = 3.08, drill: float = 1.09) -> list:
    """十五只脚三排，中间一排错开半格；两个大孔相隔 25，和中间一排在一条线上。"""
    pins = [(4.315 + r % 2 * 1.145 - 2.29 * k, edge + rows * (2 - r), drill)
            for r in range(3) for k in range(5)]
    return pins + [(-12.5, edge + rows, 3.2), (12.5, edge + rows, 3.2)]


def pair(u: float, d: float, drill: float) -> list:
    return [(-u, d, drill), (u, d, drill)]


# 位号: (图纸, 口朝哪条板边, 中线在板边上的位置, [(离中线多远, 离板边多远, 孔径), …])
# 从元件面看，口朝下，中线右边为正。长圆孔记中点和宽度
SOCKETS = {
    "J1": ("HRO TYPE-C-31-M-12，2020-12-08", "left", 27.0,
           pair(2.89, 5.79, 0.60) + pair(4.325, 6.29, 0.60) + pair(4.325, 2.11, 0.60)),
    "J2": ("HOAUC HYC06-HDR15B-060，图号 HYC-HDR13200932", "top", 43.315, vga()),
    "J3": ("Connfly DS1093-01，图号 C-DS1093-01-XXXX-B", "top", 68.8,
           pair(1.30, 8.74, 1.10) + pair(3.40, 8.74, 1.10) + pair(3.40, 11.24, 1.10)
           + pair(6.85, 5.50, 2.30) + [(0.0, 4.78, 2.30)]),
    "J5": ("SHOU HAN PJ-320D，版本 A/0", "right", 34.0, [(0.0, 1.60, 1.00), (0.0, 8.60, 1.00)]),
}


def drilled(folder: Path) -> list:
    """钻孔文件里的每一个孔：(x, y, 孔径)，从板子左上角算起，y 朝下。G85 是长圆孔，取两头的中点。"""
    out = []
    for f in sorted(folder.glob("*.drl")):
        size, now = {}, 0.0
        for t in f.read_text(encoding="utf-8").splitlines():
            if m := re.match(r"T(\d+)C([\d.]+)$", t):
                size[m[1]] = float(m[2])
            elif m := re.match(r"T(\d+)$", t):
                now = size[m[1]]
            elif t.startswith("X"):
                p = [float(v) for v in re.findall(r"[XY](-?[\d.]+)", t)]
                out.append((sum(p[0::2]) / len(p[0::2]), HIGH - sum(p[1::2]) / len(p[1::2]), now))
    return out


def spot(side: str, mid: float, u: float, d: float) -> tuple:
    """图纸上的 (离中线, 离板边) -> 板子上的 (x, y)。"""
    return {"top": (mid - u, d), "bottom": (mid + u, HIGH - d),
            "left": (d, mid + u), "right": (WIDE - d, mid - u)}[side]


def compare(holes: list, sockets: dict = SOCKETS) -> list[str]:
    """哪些孔和图纸不一样。"""
    out = []
    for ref, (paper, side, mid, want) in sockets.items():
        for u, d, drill in want:
            x, y = spot(side, mid, u, d)
            a, b, bit = min(holes, key=lambda h: (h[0] - x) ** 2 + (h[1] - y) ** 2)
            if max(abs(a - x), abs(b - y)) > NEAR + 1e-6 or abs(bit - drill) > BIT:
                out.append(f"{ref}：图纸（{paper}）在 ({x:.2f}, {y:.2f}) 要 {drill:.2f} 的孔，"
                           f"最近的一个在 ({a:.2f}, {b:.2f})，{bit:.2f}")
    return out


def main() -> int:
    holes = drilled(HERE / "out/fab")
    wrong = compare(holes)
    for t in wrong:
        print("  " + t)
    n = sum(len(s[3]) for s in SOCKETS.values())
    print(f"{'FAIL' if wrong else 'PASS'}  {len(SOCKETS)} 个插座的 {n} 个孔，{len(wrong)} 个和图纸不一样")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
