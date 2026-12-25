"""练习 nldm 的检查：在真实的 sky130 延迟表上，和随课的 libview.py 逐点比较。"""
import importlib.util
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import libview  # noqa: E402

spec = importlib.util.spec_from_file_location("answer", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

lib = libview.load(libview.resolve_lib("tt"))
rnd, bad, n = random.Random(1), 0, 0
for cell in ("nand2_1", "xor2_1", "dfxtp_1", "inv_8"):
    c, _ = libview.find_cell(lib, cell)
    t = next(a for a in c["arcs"] if "cell_rise" in a["tables"])["tables"]["cell_rise"]
    xs, ys, v = t["idx1"], t["idx2"], t["rows"]
    points = [(rnd.uniform(xs[0], xs[-1]), rnd.uniform(ys[0], ys[-1])) for _ in range(60)]
    points += [(xs[i], ys[j]) for i in range(len(xs)) for j in range(len(ys))]              # 正好在格点上
    points += [(xs[0] / 2, ys[3]), (xs[-1] * 1.2, ys[-1] * 1.1), (xs[2], ys[0] / 2)]        # 表的外面
    for slew, load in points:
        n += 1
        want = libview.lookup(t, slew, load)
        try:
            got = mod.delay(xs, ys, v, slew, load)
        except Exception as e:                                                              # noqa: BLE001
            got = f"{type(e).__name__}：{e}"
        if not isinstance(got, (int, float)) or abs(got - want) > 1e-9:
            bad += 1
            if bad <= 3:
                print(f"{cell}：转换时间 {slew:.5g} ns、负载 {load:.5g} pF，应为 {want:.6f} ns，得到 {got if isinstance(got, str) else format(got, '.6f')}")
print(f"PASS  nldm：{n} 个点全部一致" if not bad else f"FAIL  nldm：{n} 个点里有 {bad} 个不对")
sys.exit(1 if bad else 0)
