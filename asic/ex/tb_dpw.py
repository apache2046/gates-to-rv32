"""练习 dpw 的检查：把晶圆上的每一格都摆出来，四个角逐个量，和你数的比。"""
import importlib.util
import math
import sys

spec = importlib.util.spec_from_file_location("answer", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def count(w: float, h: float, diameter: float, edge: float, street: float) -> int:
    r, n = diameter / 2 - edge, 0
    a, b = int(diameter / (w + street)) + 2, int(diameter / (h + street)) + 2
    for i in range(-a, a):
        for j in range(-b, b):
            x0, y0 = i * (w + street) + street / 2, j * (h + street) + street / 2
            if all(math.hypot(x, y) <= r for x in (x0, x0 + w) for y in (y0, y0 + h)):
                n += 1
    return n


bad = []
for w, h, dia, edge, street in ((5, 5, 300, 3, 0.08), (10, 10, 300, 3, 0.08), (3.93, 5.12, 200, 3, 0.1), (26, 33, 300, 3, 0.08), (2, 7, 200, 5, 0.06), (1, 1, 100, 2, 0.05)):
    want = count(w, h, dia, edge, street)
    got = mod.dies(w, h, dia, edge, street)
    ok = got == want
    print(f"{'对' if ok else '错'}  {w:g} × {h:g} mm，{dia} mm 晶圆：{want} 颗" + ("" if ok else f"，你数出 {got}"))
    if not ok:
        bad.append("颗数")
for w, h, d in ((5, 5, 0.1), (10, 10, 0.5), (26, 33, 0.1)):
    want = math.exp(-w * h / 100 * d)
    if abs(mod.good(w, h, d) - want) > 1e-9:
        bad.append(f"{w:g} × {h:g} mm、每平方厘米 {d:g} 个缺陷时，好片的比例应为 {want:.4f}，得到 {mod.good(w, h, d):.4f}")
    price = 3000 / (count(w, h, 300, 3, 0.08) * want)
    if abs(mod.cost(w, h, 3000, d) - price) > 1e-6:
        bad.append(f"{w:g} × {h:g} mm、一片 3000 元、每平方厘米 {d:g} 个缺陷时，每颗好芯片应合 {price:.2f} 元，得到 {mod.cost(w, h, 3000, d):.2f}")
print("PASS  dpw：颗数、比例、成本都对" if not bad else "FAIL  dpw：" + bad[-1])
sys.exit(1 if bad else 0)
