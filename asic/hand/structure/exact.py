"""四个输入的小函数：证明过的最小面积，和工具做出来的比。

    python3 exact.py table [格子数]        穷举到这么大（默认 13 格，几秒；16 格要几分钟），说一说得到了多少个函数
    python3 exact.py cells                 能用的单元：名字、引脚、几格、功能
    python3 exact.py look 0x6996           查一个函数：最小的网表是什么。真值表的第 k 位是 {d,c,b,a} = k 时的值
    python3 exact.py abc [个数]            把这些函数交给 ABC 的三十二份脚本，看它有几个没有做到最小；给了个数，就随机抽这么多
    python3 exact.py polish [个数]         随机抽一些，从一张真值表出发交给打磨程序，看它有几个没有做到最小

一格是 1.2512 µm²：0.46 µm 宽、2.72 µm 高，所有单元的面积都是它的整数倍。

“证明过”靠的是每一种接法都走到。第一版漏了两种：一根线接到同一个单元的两只脚，和六个输入的单元；13,285 个“最小”里有 738 个错了。
table 会把表里的每份网表用库里的单元重新搭一遍，查功能和面积；abc 和 polish 做出比“最小”还小的，就报 FAIL。
这两道检查都抓不住漏掉的接法：第一版的 738 个错，ABC 一个也没有碰到过。能抓住它的，只有把“走到哪些、没有走到哪些”写清楚，再请别人对着看（exact.cpp 开头）。
"""
from __future__ import annotations

import itertools
import json
import random
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "lib"))
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import pdks  # noqa: E402
import polish as Q  # noqa: E402
import toolside as T  # noqa: E402
from env import tool_env  # noqa: E402

WORK = C.ROOT / "asic/hand/build/structure/exact"
SITE = 1.2512
AREA_SCRIPTS = ["area", "dch_map_a", "amap", "amap_dch", "map_a", "map_a_mfs", "nf_big", "nf_mfs", "emap", "syn3", "resyn_rs", "resyn_rs_amap", "lut_area", "AREA0", "AREA1", "AREA3",
                *(s for s in T.SCRIPTS if s.startswith("asis_") and s not in ("asis_map", "asis_dch_map", "asis_nf_fast"))]          # 照式子的样子只挑单元的；去掉三份图快的


def cells() -> list[dict]:
    """能用的单元：组合电路，不超过六个输入，每一种只留最小的那个尺寸。"""
    seen, rows = set(), []
    for c in sorted(C.library()["cells"], key=lambda c: c["area"] or 0):
        if Q.truth(c) == "-" or c["short"].startswith(Q.NO) or c["drive"] is None or c["base"] in seen or c["base"] == "buf":
            continue
        assert abs(c["area"] / SITE - round(c["area"] / SITE)) < 1e-6, c["short"]
        seen.add(c["base"])
        rows.append(c)
    return rows


def tied(k: int):
    """k 只脚接到不同的线或者同一根线，一共有几种接法。00123：头两只脚接在一起。"""
    def go(p: list[int]):
        if len(p) == k:
            yield p
            return
        for v in range(max(p, default=-1) + 2):
            yield from go([*p, v])
    return go([])


def canon(f: int, k: int) -> tuple[int, int]:
    """输入换个次序算同一个函数。"""
    return k, min(sum((f >> sum((m >> i & 1) << p[i] for i in range(k)) & 1) << m for m in range(1 << k)) for p in itertools.permutations(range(k)))


def menu() -> Path:
    """穷举用的单元表。每个单元把脚接在一起，就变成输入更少的函数；同一个函数只留最便宜的做法，贵的不会出现在最小的网表里。"""
    best: dict[tuple, tuple] = {}
    for c in cells():
        k, w, f = len(C.INS[c["short"]]), round(c["area"] / SITE), int(Q.truth(c), 16)
        for p in tied(k):
            n = max(p) + 1
            g = sum((f >> sum((m >> p[i] & 1) << i for i in range(k)) & 1) << m for m in range(1 << n))
            if any(all((g >> m & 1) == (g >> (m ^ 1 << i) & 1) for m in range(1 << n)) for i in range(n)):
                continue                                                     # 有一根线接了也白接
            key = canon(g, n)
            if key not in best or w < best[key][0]:
                best[key] = (w, c["short"], n, "".join(map(str, p)), g)
    rows = [f"{s} {w} {n} {p} 1 {g:x}" for w, s, n, p, g in best.values()]
    rows += [f"{s} {round(C.SHORT[s]['area'] / SITE)} {len(C.INS[s])} {'012'[:len(C.INS[s])] or '-'} 2 {f} {g}" for s, f, g in (("ha_1", "8", "6"), ("fa_1", "e8", "96"), ("conb_1", "1", "0"))]      # 两个输出的
    assert [C.OUTS[s] for s in ("ha_1", "fa_1", "conb_1")] == [["COUT", "SUM"], ["COUT", "SUM"], ["HI", "LO"]]
    WORK.mkdir(parents=True, exist_ok=True)
    f = WORK / "menu.txt"
    text = "\n".join(rows) + "\n"
    if not f.exists() or f.read_text(encoding="utf-8") != text:
        f.write_text(text, encoding="utf-8")
        for g in WORK.glob("min*.txt"):
            g.unlink()
    return f


def table(limit: int = 13, say: bool = False) -> dict[int, tuple[int, str]]:
    """{真值表: (格子数, 网表)}，只有面积不超过 limit 格的。"""
    src, exe, out = HERE / "exact.cpp", WORK / "exact", WORK / f"min{limit}.txt"
    lib = menu()
    if not exe.exists() or exe.stat().st_mtime < src.stat().st_mtime:
        subprocess.run(["c++", "-O3", "-march=native", "-std=c++17", "-o", str(exe), str(src)], check=True)
        for f in WORK.glob("min*.txt"):
            f.unlink()
    if not out.exists() or say:
        r = subprocess.run([str(exe), str(lib), str(limit), str(out)], capture_output=True, text=True, check=True)
        if say:
            print(r.stderr.strip())
    rows = (x.split("\t") for x in out.read_text(encoding="utf-8").split("\n") if x)
    return {int(a): (int(b), c) for a, b, c in rows}


def rebuild(how: str) -> dict:
    """表里的一行变回网表：n1=nor2_1(c,d); n2=a21oi_1(b,n1,a)。两个输出的单元，n1#0 是它的第一个输出；1#0、1#1 是整个电路取哪个输出。"""
    n = C.Net("fn", x=("input", 4), y=("output", 1))
    w = dict(zip("abcd", n.x))
    how, _, pick = how.partition("$")
    for g in filter(None, how.split("; ")):
        o, cell, args = re.fullmatch(r"(\w+)=(\w+)\((.*)\)", g).groups()
        r = getattr(n, cell)(*[w[q] for q in args.split(",") if q])
        if cell == "conb_1":
            w["1"], w["0"] = r
        elif isinstance(r, list):
            w[f"{o}#0"], w[f"{o}#1"] = r
        w[o] = r[int(pick or 0)] if isinstance(r, list) else r
    n.y[0] = w[o] if how else w[pick]
    return n.module()


def verify(t: dict) -> int:
    """每一行都用库里的单元重新搭出来，算一遍功能，加一遍面积。"""
    for f, (w, how) in t.items():
        if "=" not in how:
            continue                                                         # 就是输入自己
        m = rebuild(how)
        got = J.value(m, {"x": [0xAAAA, 0xCCCC, 0xF0F0, 0xFF00]}, 0xFFFF)["y"][0]
        if got != f or abs(C.area(m) - w * SITE) > 1e-6:
            sys.exit(f"FAIL  {f:#06x}：{how} 算出 {got:#06x}，{C.area(m):.2f} µm²")
    return len(t)


def family(f: int) -> int:
    """四个输入换个次序，还是同一个电路：每一族只留最小的那个编号。"""
    return min(sum((f >> sum((k >> i & 1) << p[i] for i in range(4)) & 1) << k for k in range(16)) for p in itertools.permutations(range(4)))


def families(t: dict) -> list[int]:
    """要两个以上单元的函数；输入换个次序的算一族，每族一个。"""
    return sorted({family(f) for f, (w, how) in t.items() if ";" in how})


def sample(t: dict, n: int, seed: int = 1) -> list[int]:
    fam = families(t)
    return random.Random(seed).sample(fam, min(n, len(fam)))


def by_abc(funcs: list[int], orders: int = 3) -> dict[int, tuple[float, str]]:
    """每个函数一套自己的输入，几百个放在同一份 BLIF 里。返回 {函数: (最好的面积, 哪份脚本)}。
    几百个函数互不相干，可是谁先谁后，ABC 的结果会差一点点；所以换几种次序都做一遍，取最好的。"""
    best: dict[int, tuple[float, str]] = {}
    for k in range(orders):
        for f, (a, s) in _abc_once(funcs if not k else random.Random(k).sample(funcs, len(funcs))).items():
            if f not in best or a < best[f][0] - 1e-6:
                best[f] = (a, s)
    return best


def _abc_once(funcs: list[int]) -> dict[int, tuple[float, str]]:
    body = [".model t", ".inputs " + " ".join(f"{x}{i}" for i in range(len(funcs)) for x in "abcd"), ".outputs " + " ".join(f"y{i}" for i in range(len(funcs)))]
    for i, f in enumerate(funcs):
        body += [f".names a{i} b{i} c{i} d{i} y{i}"] + ["".join(str(k >> j & 1) for j in range(4)) + " 1" for k in range(16) if f >> k & 1]
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "many.blif").write_text("\n".join(body + [".end"]) + "\n", encoding="utf-8")
    best: dict[int, tuple[float, str]] = {}
    for s in AREA_SCRIPTS:
        steps = [x.replace("{D}", "-D 100000") for x in T.SCRIPTS[s] if x and not x.startswith("print")]
        # 只比面积：不插缓冲、不放大单元
        steps = [x for x in steps if not x.startswith(("buffer", "upsize", "dnsize", "stime"))]
        cmd = [f"read_lib -w {' '.join('-X ' + x for x in T.DONT)} {C.LIB['tt']}", "read_blif many.blif", *steps, "topo", "write_blif many_out.blif"]
        (WORK / "many_out.blif").unlink(missing_ok=True)
        (WORK / "many.abc").write_text("\n".join(cmd) + "\n", encoding="utf-8")
        subprocess.run(["yosys-abc", "-f", "many.abc"], cwd=WORK, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
        if not (WORK / "many_out.blif").exists():
            continue
        drive = {}
        for line in (WORK / "many_out.blif").read_text(encoding="utf-8").replace("\\\n", " ").split("\n"):
            x = line.split()
            if x[:2] in ([".gate", "_const0_"], [".gate", "_const1_"]):             # 要用常数，就算一只 conb_1
                drive[x[2].split("=", 1)[1]] = (x[2], C.SHORT["conb_1"]["area"], [])
            elif x[:1] == [".gate"]:
                pins = dict(q.split("=", 1) for q in x[2:])
                outs = C.OUTS[pdks.short_of(C.PDK, x[1])]
                for o in outs:
                    if o in pins:
                        drive[pins[o]] = (tuple(pins.values()), C.INFO[x[1]]["area"], [v for k, v in pins.items() if k not in outs])
            elif x[:1] == [".names"] and len(x) == 3:
                drive[x[2]] = (x[2], 0.0, [x[1]])
        for i, f in enumerate(funcs):
            seen, stack, a = set(), [f"y{i}"], 0.0
            while stack:
                w = stack.pop()
                if w in drive and drive[w][0] not in seen:
                    seen.add(drive[w][0])
                    a += drive[w][1]
                    stack += drive[w][2]
            if f not in best or a < best[f][0] - 1e-6:
                best[f] = (a, s)
    return best


def module(f: int) -> dict:
    """一个明显能算对、但很笨的起点：每个 1 一个四输入的与，再或起来。"""
    n = C.Net("fn", x=("input", 4), y=("output", 1))
    inv = [n.inv_1(b) for b in n.x]
    terms = [n.and4_1(*[n.x[j] if k >> j & 1 else inv[j] for j in range(4)]) for k in range(16) if f >> k & 1]
    while len(terms) > 1:
        terms.append(n.or2_0(terms.pop(0), terms.pop(0)))
    n.y[0] = terms[0]
    return n.module()


def by_polish(funcs: list[int], tries: int = 3, moves: int = 20000) -> dict[int, float]:
    out = {}
    for f in funcs:
        for seed in range(tries):
            m = Q.whole(module(f), 0, 0.0, moves, seed + 1, proof=False)
            if J.check(m, lambda v: {"y": f >> v["x"] & 1}, 200):
                raise RuntimeError(f"{f:#06x} 打磨之后不对了")
            out[f] = min(out.get(f, 1e9), C.area(m))
    return out


def report(t: dict, got: dict[int, float], who: str) -> list[tuple]:
    rows = sorted(((a - t[f][0] * SITE, f, a) for f, a in got.items()), reverse=True)
    late, under = [r for r in rows if r[0] > 0.01], [r for r in rows if r[0] < -0.01]
    if under:
        sys.exit(f"FAIL  {who}：有 {len(under)} 个比“最小”还小，穷举漏了东西。例如 {under[-1][1]:#06x}")
    low, all_ = sum(t[f][0] * SITE for f in got), sum(got.values())
    print(f"每一族的最小面积都证明过。{who}：\n  有 {len(got) - len(late)} 个做到最小，{len(late)} 个没有；合起来大 {100 * (all_ / low - 1):.1f}%")
    return rows


def main() -> int:
    a = sys.argv[1:]
    if a[:1] == ["table"]:
        t = table(int(a[1]) if len(a) > 1 else 13, say=True)
        for w in range(3, max(w for w, _ in t.values()) + 1):
            print(f"  恰好 {w:>2} 格（{w * SITE:5.2f} µm²）：{sum(x == w for x, _ in t.values()):>6} 个函数")
        print(f"PASS  {verify(t)} 份网表用库里的单元重新搭了一遍，功能和面积都对")
        return 0
    if a[:1] == ["cells"]:
        for c in cells():
            s = c["short"]
            print(f"  {s:<12}{round(c['area'] / SITE):>3} 格  ({', '.join(C.INS[s])})　{next(p['function'] for p in c['pins'] if p['direction'] == 'output')}")
        return 0
    if a[:1] == ["look"]:
        f = int(a[1], 0)
        t = table()
        print(f"{f:#06x}：" + (f"{t[f][0]} 格，{t[f][0] * SITE:.2f} µm²　{t[f][1]}" if f in t else "超过 13 格（16.27 µm²），这张表里没有"))
        return 0
    if a[:1] in (["abc"], ["polish"]):
        n = int(a[1]) if a[1:] and a[1].isdigit() else (0 if a[0] == "abc" else 40)
        t = table()
        funcs = sample(t, n) if n else families(t)
        print(f"13 格以内、要两个以上单元的函数，输入换个次序算同一族，一共 {len(families(t))} 族" + (f"，随机抽 {len(funcs)} 族" if n else ""))
        if a[0] == "abc":
            got = by_abc(funcs)
            rows = report(t, {f: x for f, (x, _) in got.items()}, f"ABC，{len(AREA_SCRIPTS)} 份省面积的脚本，每一族取最好的一份")
            print("差得最多的几个：")
            for d, f, x in rows[:6]:
                print(f"  {f:#06x}　ABC {x:5.2f}　最小 {t[f][0] * SITE:5.2f}　{t[f][1]}")
        else:
            report(t, by_polish(funcs), "打磨程序，三个种子取最好")
        if "--json" in a:
            print(json.dumps([[f, t[f][0], round(x / SITE)] for d, f, x in rows]))
        return 0
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main())
