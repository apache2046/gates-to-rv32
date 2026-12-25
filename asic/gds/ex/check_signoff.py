"""检查“签核与开源流片”一章的练习：python3 ex/check_signoff.py 名字 文件。通过时打印 PASS 并以 0 退出。"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GDS = HERE.parent
sys.path.insert(0, str(GDS.parents[1] / "tools"))
UM = 1000


def done(name: str, bad: list[str]) -> int:
    for x in bad:
        print("  ✗ " + x)
    print(f"FAIL  {name}：{len(bad)} 处不对" if bad else f"PASS  {name}")
    return 1 if bad else 0


# ───────────────────────────────── 画图形的两道 ─────────────────────────────────
def boxes(path: Path, layers: tuple[str, ...]) -> tuple[list[tuple], list[str]]:
    """读矩形清单：[(层, 左, 下, 右, 上, 能不能动, 行号)]，坐标换成 nm。"""
    import gds_rules  # noqa: F401  它要用 KLayout 的模块，没有就换成虚拟环境里的 Python 重新来；要赶在打印任何东西之前
    out, bad = [], []
    for k, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        w = line.split("#")[0].split()
        if not w:
            continue
        try:
            xy = [float(v) for v in w[1:5]]
            assert w[0] in layers and len(xy) == 4
        except (ValueError, AssertionError):
            bad.append(f"第 {k} 行看不懂：{line.strip()[:50]}（要写成：层 左 下 右 上，层是 {'、'.join(layers)}）")
            continue
        nm = [round(v * UM) for v in xy]
        if any(abs(v * UM - n) > 1e-6 or n % 5 for v, n in zip(xy, nm)):
            bad.append(f"第 {k} 行：坐标要是 0.005 的整数倍")
        elif nm[0] >= nm[2] or nm[1] >= nm[3]:
            bad.append(f"第 {k} 行：左要小于右，下要小于上")
        else:
            out.append((w[0], *nm, "!" in w, k))
    return out, bad


def region(rects: list[tuple], layer: str):
    from gds_rules import kdb
    r = kdb.Region()
    for ly, x0, y0, x1, y1, *_ in rects:
        if ly == layer:
            r.insert(kdb.Box(x0, y0, x1, y1))
    return r.merged()


def drc(rects: list[tuple]) -> list[str]:
    """tools/gds_rules.py 里的五条，再加上第 2 层金属的宽和间距。"""
    from gds_rules import RULES
    m1, via, m2 = (region(rects, n) for n in ("met1", "via", "met2"))
    more = [("m2.1", "第 2 层金属最细 0.140 µm", lambda a, v, b: b.width_check(140).polygons()), ("m2.2", "两块第 2 层金属至少相隔 0.140 µm", lambda a, v, b: b.space_check(140).polygons())]
    out = []
    for name, text, rule in [*RULES, *more]:
        for p in rule(m1, via, m2).merged().each():
            b = p.bbox()
            out.append(f"{name:7}{text}：x {b.left / UM:.3f}–{b.right / UM:.3f}  y {b.bottom / UM:.3f}–{b.top / UM:.3f}")
    return out


def groups(rects: list[tuple]) -> list[int]:
    """每个矩形属于哪一块连通的导体：同一层碰上就连，通孔把上下两层连起来。"""
    who = list(range(len(rects)))

    def find(k: int) -> int:
        while who[k] != k:
            k = who[k]
        return k
    for i, a in enumerate(rects):
        for j, b in enumerate(rects[:i]):
            if (a[0] == b[0] or "via" in (a[0], b[0])) and a[1] <= b[3] and b[1] <= a[3] and a[2] <= b[4] and b[2] <= a[4]:
                who[find(i)] = find(j)
    return [find(k) for k in range(len(rects))]


FIXED = {"A": ("met1", 0, 1000, 300, 1300), "B": ("met1", 4000, 3000, 4300, 3300), "C": ("met1", 1500, 3340, 3700, 3480)}


def drcfix(path: Path) -> int:
    rects, bad = boxes(path, ("met1", "via", "met2"))
    if bad:
        return done("drcfix", bad)
    at = {n: next((k for k, r in enumerate(rects) if r[:5] == v), None) for n, v in FIXED.items()}
    bad += [f"{n} 不见了或者挪动了，它是别人的东西" for n, k in at.items() if k is None]
    bad += [f"第 {r[6]} 行：通孔只能是 0.15 见方" for r in rects if r[0] == "via" and (r[3] - r[1], r[4] - r[2]) != (150, 150)]
    if not bad:
        g = groups(rects)
        if g[at["A"]] != g[at["B"]]:
            bad.append("A 和 B 没有连上")
        if g[at["C"]] in (g[at["A"]], g[at["B"]]):
            bad.append("C 和你的线碰上了，短路")
    errs = drc(rects)
    print(f"  {len(rects)} 个矩形，DRC {len(errs)} 处错")
    return done("drcfix", bad + errs)


def initials(path: Path) -> int:
    rects, bad = boxes(path, ("met1",))
    if bad:
        return done("initials", bad)
    bad += [f"第 {r[6]} 行画到 12 × 6 µm 的框外面去了" for r in rects if r[1] < 0 or r[2] < 0 or r[3] > 12000 or r[4] > 6000]
    for y in range(5800, 0, -400):                            # 用字符画出来看一眼：一格 0.2 × 0.4 µm
        line = "".join("█" if any(r[1] <= x < r[3] and r[2] <= y < r[4] for r in rects) else "·" for x in range(100, 12000, 200))
        print("  " + line)
    m1 = region(rects, "met1")
    blobs = [p.bbox() for p in m1.each()]
    tall = [b for b in blobs if b.height() >= 2000]
    if len(tall) < 2:
        bad.append(f"至少两个字母，每个至少 2 µm 高；现在够高的只有 {len(tall)} 个")
    return done("initials", bad + drc(rects))


# ───────────────────────────────── 读 LVS 报告 ─────────────────────────────────
LVS = {
    "版图比网表多几根线": ("1", "看 Number of nets 那一行，左右各是多少"),
    "断开的是网表里的哪根线": ("_09_", "看 NET mismatches 下面，右边列出来的那根线叫什么"),
    "它在网表里一共接着几个引脚": ("10", "右边那一列等号后面的数加起来"),
    "断开以后，还接着驱动的那一半有几个引脚": ("3", "左边有两组，找有输出脚（X、Y、Q）的那一组，把等号后面的数加起来"),
    "另一半有几个引脚": ("7", "左边的另一组，等号后面的数加起来；两半应当正好是总数"),
}


def lvs(path: Path) -> int:
    got = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*([^=#]+?)\s*=\s*([^#]*)", line)
        if m:
            got[m[1]] = m[2].strip()
    bad = []
    for k, (want, tip) in LVS.items():
        v = got.get(k, "")
        if v in ("", "?", "？"):
            bad.append(f"{k}：还没有填")
        elif v.strip("\\ ") != want:
            bad.append(f"{k}：{v} 不对。{tip}")
    return done("lvs", bad)


# ───────────────────────────────── 复位 ─────────────────────────────────
def por(path: Path) -> int:
    from env import tool_env
    from gds import BUILD
    from gds_reset import study
    work = BUILD / "reset"
    work.mkdir(parents=True, exist_ok=True)
    exe = work / f"ex_{path.parent.name}.vvp"
    for cmd in (["iverilog", "-g2012", "-o", str(exe), "-s", "tb_por", str(path), str(HERE / "tb_por.sv")], ["vvp", "-n", str(exe)]):
        r = subprocess.run(cmd, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True)
        out = "\n".join(x for x in (r.stdout + r.stderr).splitlines() if "$finish" not in x)
        if r.returncode:
            print(out)
            return done("por", ["编译或仿真没有成功"])
    print(out.replace("PASS  时序", "  按下、放开的时机都对"))
    if "PASS" not in out:
        return 1
    n = study(path, quiet=True)
    return done("por", [f"综合成网表再通电：有 {n} 种上电状态，一个周期的复位都没有"] if n else [])


if __name__ == "__main__":
    sys.exit({"drcfix": drcfix, "initials": initials, "lvs": lvs, "por": por}[sys.argv[1]](Path(sys.argv[2]).resolve()))
