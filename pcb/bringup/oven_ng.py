"""oven.py 算得对吗：和一条公式比，再请 ngspice 把整块板重新算一遍。

    python3 oven_ng.py                      回流焊炉
    python3 oven_ng.py --way plate          加热台
热和电是同一种方程：温度当电压，热流当电流，热容当电容，传热当电阻。所以电路仿真器也能算一块进炉子的板。
这里把 oven.py 的格子和零件原样写成电容、电阻和随温度变的电流源，时间怎么一步步走，由 ngspice 自己决定。
"""
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

import board
import oven
from show import answer, given, table


def plain(ramp=1.5, h=50.0, end=200.0):
    """一块光板，没有零件，没有辐射，空气每秒升 ramp 度。返回（程序算的，公式算的）落后多少度。"""
    area, cap = (oven.CELL * 1e-3) ** 2, oven.SHEET * oven.CELL ** 2 * 1e-3
    tau = cap / (2 * h * area)
    x, t = 0.0, 0.0
    while t < end:
        x += oven.STEP / tau * (ramp * t - x)
        t += oven.STEP
    return ramp * t - x, ramp * tau * (1 - math.exp(-t / tau)), tau


def deck(b, points, way):
    nx, ny, parts, shade = oven.grid(b)
    high, low, follow = oven.WAYS[way]
    area, cap = (oven.CELL * 1e-3) ** 2, oven.SHEET * oven.CELL ** 2 * 1e-3
    up = "a" if follow else "r"

    def shine(black, x, y):
        return f"{black * 5.67e-8:g}*(pow(V({x})+273.15,2)+pow(V({y})+273.15,2))*(V({x})+V({y})+546.3)"
    out = ["* a board in the oven", f"Va a 0 PWL({' '.join(f'{t:g} {v:g}' for t, v in points)})", f"Vr r 0 {oven.ROOM:g}"]
    for k in range(nx * ny):
        out.append(f"C{k} n{k} 0 {cap:g} IC={oven.ROOM:g}")
        if k % nx + 1 < nx:
            out.append(f"Rx{k} n{k} n{k + 1} {1 / oven.ACROSS:g}")
        if k + nx < nx * ny:
            out.append(f"Ry{k} n{k} n{k + nx} {1 / oven.ACROSS:g}")
        out.append(f"Bt{k} {up} n{k} I={area * (1 - shade[k]):g}*({high:g}+{shine(0.9, up, f'n{k}')})*(V({up})-V(n{k}))")
        out.append(f"Bb{k} a n{k} I={area:g}*({low if follow else oven.GAP:g}+{shine(0.9, 'a', f'n{k}')})*(V(a)-V(n{k}))")
    for ref, heat, skin, legs, black, cells in parts:
        out.append(f"Cp{ref} p{ref} 0 {heat:g} IC={oven.ROOM:g}")
        out.append(f"Bp{ref} {up} p{ref} I={skin:g}*({high:g}+{shine(black, up, f'p{ref}')})*(V({up})-V(p{ref}))")
        out += [f"Rp{ref}_{k} p{ref} n{k} {1 / (legs * w):g}" for k, w in cells]
    seat = {p[0]: p[5] for p in parts}
    want = ["+".join([f"v(p{r})"] if what == "body" else [f"{w:g}*v(n{k})" for k, w in seat[r]]) for r, what, *_ in oven.WATCH]
    return "\n".join([*out, ".control", f"tran 1 {points[-1][0]:g} 0 1 uic", "set wr_singlescale", *(f"let w{i} = {e}" for i, e in enumerate(want)),
                      "wrdata out.txt " + " ".join(f"w{i}" for i in range(len(want))), "quit", ".endc", ".end", ""])


def main():
    way = given("way", "oven")
    got, want, tau = plain()
    b, points = board.load("g1"), oven.curve(oven.RECIPES[way, 0])
    mine = oven.bake(b, points, way)
    exe = shutil.which("ngspice")
    rows = []
    if exe:
        with tempfile.TemporaryDirectory() as d:
            Path(d, "t.sp").write_text(deck(b, points, way), encoding="utf-8")
            subprocess.run([exe, "-b", "t.sp"], cwd=d, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            other = [tuple(map(float, r.split())) for r in Path(d, "out.txt").read_text().splitlines()]
        for k, w in enumerate(oven.WATCH):
            rows.append((w[3], max(r[2][k] for r in mine), max(r[k + 1] for r in other)))
    if answer({"tau": tau, "lag": [got, want], "rows": rows}):
        return
    print(f"  光板，每秒升 1.5 °C：公式说最后落后 1.5 × {tau:.1f} 秒 = {want:.1f} °C，程序算出 {got:.1f} °C")
    if not exe:
        print("SKIP  没有找到 ngspice，整块板的比较不做（装法见“模拟电路仿真”那一章）")
        return
    table(("哪里", "这里最高 °C", "ngspice 最高 °C"), [(n, f"{x:.1f}", f"{y:.1f}") for n, x, y in rows])
    print(f"  最多差 {max(abs(x - y) for _, x, y in rows):.1f} °C")


if __name__ == "__main__":
    main()
