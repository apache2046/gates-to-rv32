"""检查练习：python3 judge.py 名字 目录。make ex-名字 用的就是它；目录是 ex 或者 sol。只用标准库，bank 另外要 Icarus。"""
from __future__ import annotations

import importlib.util
import random
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "tools")]
import latch  # noqa: E402
import size  # noqa: E402
from env import tool_env  # noqa: E402


def say(ok: bool, text: str) -> bool:
    print(("  ok    " if ok else "  不对  ") + text)
    return ok


def module(path: Path):
    spec = importlib.util.spec_from_file_location("answer", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ───────────────────────── diesize：芯片要多大 ─────────────────────────
def diesize(path: Path) -> bool:
    big = size.for_pads(100)
    room = (big - 2 * size.BORDER) ** 2 / 1e6
    small = max(50 * 25 + 2 * size.CORNER + 2 * size.EDGE, size.for_core(2.0))
    want = {"side_um": big, "used": 2.0 / room, "core_mm2": room, "narrow_um": small, "euro": (big ** 2 - small ** 2) / 1e6 * size.EURO}
    hint = {"narrow_um": (1890, "焊盘是放得下了，电路还放得下吗"), "side_um": (2000, "两头的角和外面的空地也要算"), "used": (2.0 / (big ** 2 / 1e6), "分母要用环里面的面积，不是整颗芯片的")}
    text, ok = path.read_text(encoding="utf-8"), True
    for k, v in want.items():
        m = re.search(rf"^{k}\s*=\s*([\d.,]+)", text, re.M)
        if not m:
            ok = say(False, f"{k:<10} 还没有填")
            continue
        got = float(m[1].replace(",", ""))
        good = abs(got - v) <= 0.02 * v
        near = k in hint and abs(got - hint[k][0]) <= 0.02 * hint[k][0]
        ok &= say(good, f"{k:<10} {got:g}" + ("" if good else f"：{hint[k][1]}" if near else ""))
    return ok


# ───────────────────────── taps：抽头放在哪里 ─────────────────────────
LONG, MOST, INJ = 120.0, 12, 4e-3


def taps(path: Path) -> bool:
    at = sorted(float(t.split("#")[0]) for t in path.read_text(encoding="utf-8").splitlines() if t.split("#")[0].strip())
    if not at or at[0] < 0 or at[-1] > LONG:
        return say(False, f"位置要在 0 到 {LONG:g} 之间，至少一个")
    ok = say(len(at) <= MOST, f"{len(at)} 个抽头（最多 {MOST} 个）")
    far = max(at[0], LONG - at[-1], *((b - a) / 2 for a, b in zip(at, at[1:])))
    ok &= say(far <= 20, f"最远的晶体管离抽头 {far:.2f} µm，版图规则允许 20 µm")
    after = latch.run(far, INJ)[-1][1] * 1e3
    return say(after < 0.01, f"往那里灌 {INJ * 1e3:g} mA：" + (f"锁住了，灌完以后电源还在流 {after:.0f} mA" if after >= 0.01 else "灌完就恢复了")) and ok


# ───────────────────────── bank：四块宏拼成一块 ─────────────────────────
def bank(path: Path) -> bool:
    work = HERE / "build" / "ex"
    work.mkdir(parents=True, exist_ok=True)
    cmd = ["iverilog", "-g2012", "-Wall", "-Wno-timescale", "-s", "tb_bank", "-o", str(work / "bank.vvp"), str(HERE / "ex" / "tb_bank.sv"), str(path)]
    p = subprocess.run(cmd, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if p.returncode:
        print(p.stdout.decode("utf-8", "replace"))
        return say(False, "编译没有通过")
    p = subprocess.run(["vvp", "-n", str(work / "bank.vvp")], env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = p.stdout.decode("utf-8", "replace")
    print("\n".join(t for t in text.splitlines() if not t.startswith(("PASS", "FAIL")) and "$finish" not in t) or text.splitlines()[0].replace("PASS  bank：", "  ok    "))
    return p.returncode == 0 and "PASS" in text


# ───────────────────────── dummy：补填充 ─────────────────────────
SIDE, LOW, HIGH = 60.0, 0.35, 0.60
MIN, MAX, GAP = 1.0, 5.0, 0.42


def wires() -> list[tuple]:
    text = (HERE / "ex" / "dummy_wires.txt").read_text(encoding="utf-8")
    return [tuple(float(x) for x in t.split()) for t in text.splitlines() if t.strip() and t[0] != "#"]


def dummy(path: Path) -> bool:
    fill, ok, eps = module(path).fill, True, 1e-6
    for zh, ws in (("空地", []), (f"真芯片里最忙的一处（{len(wires())} 段线）", wires())):
        got = [tuple(float(v) for v in b) for b in fill([*ws], SIDE)]
        area = sum((c - a) * (d - b) for a, b, c, d in [*ws, *got]) / SIDE ** 2
        wrong = next((f"({b[0]:.2f}, {b[1]:.2f}) 的那块 {b[2] - b[0]:.2f} × {b[3] - b[1]:.2f}，大小不合规则或者出了界" for b in got
                      if not all(MIN - eps <= s <= MAX + eps for s in (b[2] - b[0], b[3] - b[1])) or min(b) < -eps or max(b) > SIDE + eps), "")
        far = lambda p, q: p[2] + GAP <= q[0] + eps or q[2] + GAP <= p[0] + eps or p[3] + GAP <= q[1] + eps or q[3] + GAP <= p[1] + eps  # noqa: E731
        for i, p in enumerate(got):
            wrong = wrong or next((f"({p[0]:.2f}, {p[1]:.2f}) 和 ({q[0]:.2f}, {q[1]:.2f}) 靠得比 0.42 µm 近" for q in [*ws, *got[:i]] if not far(p, q)), "")
        if wrong:
            ok = say(False, f"{zh}：{wrong}")
            continue
        ok &= say(LOW <= area <= HIGH, f"{zh}：补了 {len(got)} 块，金属占 {area * 100:.1f} %" + ("" if LOW <= area <= HIGH else "，太空" if area < LOW else "，太满"))
    return ok


# ───────────────────────── probe：版图上的万用表 ─────────────────────────
def edge(kinds: list[str]) -> tuple[list, list]:
    """芯片的一条边：每个 IO 单元 10 µm 宽，焊盘在外面，电源环（M3）从头通到尾，一个单元一段，边贴着边。信号从环底下（M1）钻进去。"""
    shapes, pads = [], []
    for k, name in enumerate(kinds):
        x = 10.0 * k
        shapes += [("M3", x + 1, 0, x + 9, 8), ("M3", x + 4, 8, x + 6, 12), ("V2", x + 4.5, 10.5, x + 5.5, 11.5)]          # 焊盘，引出的一段，过孔
        shapes += [("M3", x, 20, x + 10, 24), ("M3", x, 26, x + 10, 30)]                                                   # 两道环：IOVDD 和 IOVSS
        pads.append((name, "M3", x + 5, 4))
        if name == "IOVDD":
            shapes += [("M2", x + 4, 10, x + 6, 23), ("V2", x + 4.5, 21, x + 5.5, 22)]
        elif name == "IOVSS":
            shapes += [("M2", x + 4, 10, x + 6, 29), ("V2", x + 4.5, 27, x + 5.5, 28)]
        else:
            shapes += [("M2", x + 4, 10, x + 6, 18), ("V1", x + 4.5, 16, x + 5.5, 17), ("M1", x + 4, 15, x + 6, 40)]
    return shapes, pads


def cases() -> list[tuple]:
    """（说明，图形，焊盘，断开的，短路的）。答案是照着改动写下来的，不是算出来的。"""
    kinds = ["IOVDD", "A", "IOVDD", "IOVSS", "B", "IOVDD"]
    out = []

    def case(zh, change, cut, short):
        s, p = edge(kinds)
        s, p = change(s, p) or (s, p)
        out.append((zh, s, p, cut, short))

    def swap(old, new):
        def f(s, p):
            assert s.count(old) == 1, old
            s[s.index(old):s.index(old) + 1] = new
        return f

    case("好的", lambda s, p: None, [], [])
    case("一个 IOVDD 焊盘和单元之间差 0.01 µm", swap(("M3", 4.0, 8, 6.0, 12), [("M3", 4.0, 8.01, 6.0, 12)]), ["IOVDD"], [])
    case("少了一个过孔", swap(("V2", 24.5, 21, 25.5, 22), []), ["IOVDD"], [])
    case("电源环上断开一道缝", swap(("M3", 40.0, 20, 50.0, 24), [("M3", 40.005, 20, 50.0, 24)]), ["IOVDD"], [])
    case("多了一个过孔，两道环短路", lambda s, p: s.append(("V2", 34.5, 21, 35.5, 22)), [], [("IOVDD", "IOVSS")])
    case("两根信号线连上了", lambda s, p: s.append(("M1", 16.0, 35, 44.0, 36)), [], [("A", "B")])
    case("两根线只碰到一个角", lambda s, p: s.extend([("M1", 16.0, 35, 30.0, 36), ("M1", 30.0, 36, 44.0, 37)]), [], [])
    case("线从别的层底下穿过去，没有过孔", lambda s, p: s.extend([("M1", 0, 21, 14, 22), ("M2", 14, 32, 60, 33)]), [], [])
    case("焊盘的名字标在了空地上", lambda s, p: (s, [*p[:4], ("B", "M3", 45.0, 50.0), *p[5:]]), ["B"], [])
    return out


def reference(shapes: list, pads: list) -> tuple[list, list]:
    """另一种写法：从每个焊盘出发往外走，走到哪里算哪里。"""
    nxt = {"M1": ("M1", "V1"), "V1": ("M1", "V1", "M2"), "M2": ("V1", "M2", "V2"), "V2": ("M2", "V2", "M3"), "M3": ("V2", "M3")}

    def near(s, t):
        w, h = min(s[3], t[3]) - max(s[1], t[1]), min(s[4], t[4]) - max(s[2], t[2])
        return t[0] in nxt[s[0]] and w >= 0 and h >= 0 and w + h > 0

    reach = []
    for name, layer, x, y in pads:
        seen = {k for k, s in enumerate(shapes) if s[0] == layer and s[1] <= x <= s[3] and s[2] <= y <= s[4]}
        todo = list(seen)
        while todo:
            s = shapes[todo.pop()]
            new = {k for k, t in enumerate(shapes) if k not in seen and near(s, t)}
            seen |= new
            todo += new
        reach.append((name, frozenset(seen)))
    names = sorted({n for n, _ in reach})
    by = {n: {r for m, r in reach if m == n} for n in names}
    return [n for n in names if len(by[n]) > 1 or frozenset() in by[n]], [(a, b) for i, a in enumerate(names) for b in names[i + 1:] if (by[a] & by[b]) - {frozenset()}]


def scrambled(seed: int) -> tuple[list, list]:
    """一条长边，随手拿掉几样、挪动几样、多画几样。"""
    rnd = random.Random(seed)
    s, p = edge([rnd.choice(("IOVDD", "IOVSS", f"S{k:02d}")) for k in range(24)])
    for _ in range(3):
        s.pop(rnd.randrange(len(s)))
    for _ in range(3):
        k = rnd.randrange(len(s))
        s[k] = (s[k][0], s[k][1] + 0.01, *s[k][2:])
    for _ in range(3):
        x, y = rnd.randrange(0, 200), rnd.randrange(8, 38)
        s.append((rnd.choice(("M1", "M2")), x, y, x + rnd.randrange(5, 40), y + 1))
    rnd.shuffle(s)
    return s, p


def probe(path: Path) -> bool:
    fn, ok = module(path).check, True

    def ask(s, p):
        try:
            a, b = fn([*s], [*p])
            return sorted(a), sorted(tuple(x) for x in b)
        except (TypeError, ValueError) as e:
            return f"返回的不是两张单子：{e}", None

    for zh, s, p, cut, short in cases():
        got = ask(s, p)
        good = got == (cut, short)
        ok &= say(good, zh + ("" if good else f"：应当报断开 {cut}、短路 {short}，你报的是 {got[0]}、{got[1]}"))
    seeds = [k for k in range(40) if any(reference(*scrambled(k)))][:12]
    same = sum(ask(*scrambled(k)) == reference(*scrambled(k)) for k in seeds)
    return say(same == len(seeds), f"{len(seeds)} 条随手弄乱的长边，{same} 条和另一种写法的结果一样") and ok


def main(argv: list[str]) -> int:
    known = {"diesize": diesize, "taps": taps, "bank": bank, "dummy": dummy, "probe": probe}
    if len(argv) != 2 or argv[0] not in known:
        sys.exit(__doc__)
    name, folder = argv[0], HERE / argv[1]
    path = next((p for p in folder.glob(f"{name}.*") if p.suffix in (".txt", ".py", ".sv")), None)
    if path is None:
        print(f"FAIL  {name}：{folder.name}/ 里没有 {name} 的文件")
        return 1
    ok = known[name](path)
    print(f"{'PASS' if ok else 'FAIL'}  {name}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
