"""哪种配方适合哪种电路：同一份 RTL，不点任何单元的名，只换交给 ABC 的那几行命令。

    python3 recipes.py                 全部试一遍，几分钟；结果写进 data/recipes.json
    python3 recipes.py show            打印上一次的结果
    python3 recipes.py text            把每种配方要敲的命令打印出来
    python3 recipes.py use rtl/sum8.sv sum8          你自己的设计：全部配方试一遍，写出最小那一份的 Yosys 脚本 build/TOP_best.ys

时间放得很宽，只看面积，都用 tune.py 调过大小号。
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import adders  # noqa: E402
import bench as B  # noqa: E402
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import mine  # noqa: E402
import mult  # noqa: E402
import rival as R  # noqa: E402
import torl  # noqa: E402
import tune as T  # noqa: E402

RTL = "asic/hand/gate/rtl/"
USUAL = ("area", "speed", "A0", "A1", "A2", "A3", "A4", "D0", "D1", "D2", "D3", "D4")       # 课程的两份和 LibreLane 的十种策略
pad = lambda x, n: x + " " * (n - sum(2 if ord(c) > 0x2e80 else 1 for c in x))  # noqa: E731
SHOW = ("K9", "K9x", "C9", "T5", "E1", "E5")


def eq(m: dict, top: str, name: str) -> list[str]:
    return [os.path.relpath(torl.write(m, top, HERE / "build/rtl" / f"{name}.sv"), C.ROOT)]


def cases() -> dict:
    """名字: (文件, 顶层, 前半段, 最多允许多慢)。"""
    return {
        "32 位二选一，一行 RTL": ([RTL + "busmux.sv"], "busmux", "", 3000),
        "移位器，一个右移": ([RTL + "shift32_rev.sv"], "shift32", "", 6000),
        "五门全加器的链，写成式子": (eq(adders.ripple(32, "gates"), "add32", "r_chain5"), "add32", "", 12500),
        "全加器的链，写成式子": (eq(adders.ripple(32), "add32", "r_chain"), "add32", "", 20000),
        "小于，Ling 的写法": (eq(mine.load("lt32", "sol"), "lt32", "r_lt"), "lt32", "", 4000),
        "八个 16 位数相加": ([RTL + "sum8.sv"], "sum8", "", 12000),
        "x * y，Booth": ([RTL + "mul32.sv"], "mul32", "booth", 20000),
        "ALU，课程的 RTL": (["cpu/common/alu_pkg.sv", "cpu/common/alu.sv"], "alu", "", 9000),
        "ALU 的译码": (["cpu/common/alu_pkg.sv", RTL + "alu_ctl.sv"], "alu_ctl", "", 3000),
    }


def one(a) -> tuple:
    os.nice(10)
    name, files, top, front, slow, r, t = a
    m = R.synth("recipes", files, top, front, r, t)
    got = T.tune(m, [slow], moves=400_000 if len(m["cells"]) > 1000 else 200_000)
    return name, r, got[0]["area"] if got else C.area(m), C.count(got[0]["net"] if got else m)


def commands(r: str) -> str:
    """去掉每种都有的收尾，只留有区别的那几句。"""
    return "; ".join(x for x in R.recipe_text(r, 1000).split("\n") if x and not x.startswith(("topo", "stime", "buffer", "upsize", "dnsize")))


def run() -> None:
    every = cases()
    jobs = [(n, *c, r, t) for n, c in every.items() for r in (*USUAL, *R.PLAIN) for t in ((1000,) if r in R.NO_TARGET else (1000, 100_000))]
    best: dict = {n: {} for n in every}
    for n, r, area, kinds in B.work(one, jobs):
        k = "usual" if r in USUAL else r
        if k not in best[n] or area < best[n][k][0]:
            best[n][k] = (round(area, 1), kinds.get("fa_1", 0), r)
    (HERE / "data/recipes.json").write_text(json.dumps(best, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    show()


def show() -> None:
    best = json.loads((HERE / "data/recipes.json").read_text(encoding="utf-8"))
    print("面积 µm²，时间不限；* 是这一行最小的\n" + pad("", 28) + f"{'常见的':>7}" + "".join(f"{r:>9}" for r in SHOW))
    for n, row in best.items():
        low = min(v[0] for v in row.values())
        cell = lambda k: f"{row[k][0]:.0f}" + ("*" if row[k][0] <= 1.002 * low else " ")
        print(pad(n, 28) + f"{cell('usual'):>10}" + "".join(f"{cell(r):>9}" for r in SHOW))


def text() -> None:
    for r in SHOW:
        print(f"{r:<5}{commands(r)}")


def _synth(a) -> tuple:
    os.nice(10)
    key, src, top, front, r, t = a
    try:
        return key, front, r, t, R.synth(f"my_{top}", src, top, front, r, t)
    except RuntimeError as e:
        return key, front, r, t, str(e)[-300:]


def use(files: list[str], top: str) -> None:
    """读者自己的设计：常见的配方、全部配方、再加上全加器的映射文件，同样快的时候比面积。最后写出一份能直接拿走的 Yosys 脚本。"""
    src = [os.path.relpath(Path(f).resolve(), C.ROOT) for f in files]
    text = re.sub(r"//.*", "", " ".join(Path(f).read_text(encoding="utf-8") for f in files))
    times = bool(re.search(r"[\w)\]]\s*\*\s*[\w(]", text))                     # 有乘号：多试 Booth 编码
    ways = [("常见的配方", USUAL, ("", "booth") if times else ("",)), ("照式子映射的配方", tuple(R.PLAIN), ("", "booth") if times else ("",)),
            ("全加器的映射文件", ("K5", "C9", "MB", "keep", "area"), ("fa", "booth+fa") if times else ("fa",))]
    nets: dict = {k: [] for k in range(3)}
    jobs = [(k, src, top, f, r, t) for k, (_, rs, fronts) in enumerate(ways) for f in fronts for r in rs for t in ((1000,) if r in R.NO_TARGET else (1000, 100_000))]
    for k, f, r, t, m in B.work(_synth, jobs):
        if isinstance(m, str):
            sys.exit(f"{f} {r}：{m}")
        nets[k].append((f, r, t, m))
    base = min(J.timing(m) for *_, m in nets[0])
    at = [round(k * base, -2) for k in (1, 2, 4)]
    print(f"{top}，综合 {len(jobs)} 次；同样快的时候各要多少面积，µm²\n{pad('不超过 ps', 20)}" + "".join(f"{x:>9.0f}" for x in at))
    low: dict = {}
    for k, (name, *_) in enumerate(ways):
        for f, r, t, m in nets[k]:
            for x in T.tune(m, at, moves=300_000):
                if (k, x["target"]) not in low or x["area"] < low[k, x["target"]][0]:
                    low[k, x["target"]] = (x["area"], f, r, t, m)
        print(pad(name, 20) + "".join(f"{low[k, x][0]:>9.0f}" if (k, x) in low else f"{'—':>9}" for x in at), flush=True)
    area, f, r, t, m = min((v for (k, x), v in low.items() if x == at[-1]), key=lambda v: v[0])
    ok, say = (None, "") if times else J.prove(m, src, top)
    print("和 RTL 比：" + say if say else "里面有乘法，等价性检查多半证不动：用你自己的测试去跑网表")
    if ok is False:
        sys.exit("FAIL")
    out = HERE / "build" / f"{top}_best.ys"
    ys = max(R.OUT.glob(f"{top}_{f.replace('+', '-') or 'bk'}_{r}_{t}_*.ys"), key=lambda p: p.stat().st_mtime)
    lines = ys.read_text(encoding="utf-8").replace(ys.stem, f"{top}_best").split("\n")
    fix = lambda x: re.sub(r"(?<=[ ])(\.\./[\w./-]+)", lambda k: str((R.OUT / k[1]).resolve()), x)                    # noqa: E731
    lines = [f"write_verilog -noattr {top}_best.v" if x.startswith("write_json") else x for x in map(fix, lines)]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for x in (".abc", ".constr"):
        out.with_suffix(x).write_text(ys.with_suffix(x).read_text(encoding="utf-8"), encoding="utf-8")
    print(f"最右边一栏最小的是 {commands(r)}" + (f"，加数用映射文件 {f}" if "fa" in f else "") + f"\n综合脚本在 {out.relative_to(HERE)}：在 build/ 里运行 yosys -s {out.name}，得到网表 {top}_best.v")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a in ([], ["show"], ["text"]):
        {"": run, "show": show, "text": text}["".join(a)]()
    elif a[0] == "use" and len(a) >= 3:
        use(a[1:-1], a[-1])
    else:
        sys.exit(__doc__)
