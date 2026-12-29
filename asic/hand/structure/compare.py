"""几个故事的成绩单：同一个功能，工具能做到什么，换一个结构能做到什么。

    python3 compare.py show NAME           把 nets/NAME/ 里的网表重新检查一遍功能，重新量面积和延迟，和录下来的工具成绩放在一起
    python3 compare.py points NAME         同样的数，画图用的 JSON
    python3 compare.py tool NAME           工具一方：每份 RTL 用几百种设置综合，成绩存进 data/NAME.json（几分钟）
    python3 compare.py polish NAME [J [old|new]]   从头打磨出 nets/NAME/ 里的网表，J 个进程（十几分钟到一个多小时）

NAME：sbox crc8 crc32 mod3 tick（sbox2 只有工具一方：S 盒和它的反函数）
面积是标准单元的面积之和，延迟没有算连线。同一行里比的是“在这个时间以内，谁最小”。
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import cellnet as C  # noqa: E402
import coding  # noqa: E402
import crc  # noqa: E402
import judge as J  # noqa: E402
import lfsr  # noqa: E402
import mod3  # noqa: E402
import polish as Q  # noqa: E402
import sbox  # noqa: E402
import toolside as T  # noqa: E402

R = "asic/hand/structure/rtl/"
N = 868


def every_byte(m: dict) -> tuple[bool, str]:
    bad = J.check(m, lambda v: {"y": sbox.SBOX[v["x"]]}, 256)
    return bad is None, bad or "256 种输入全对"


def crc_next(w: int):
    return lambda c, d: crc.serial((c ^ d) & (1 << w) - 1, w) ^ (c >> w if w < 32 else 0)


def linear(w: int):
    """只有异或类单元的，用单位向量证明。混着别的门的，论证不成立：先和一份只有异或的网表证明等价，那一份再用单位向量证明。
    那一份要和它长得像，等价性证明才有结果：ref 给的是打磨的起点；没有给，就用共享过的那份。"""
    def go(m: dict, ref: dict | None = None) -> tuple[bool, str]:
        ok, say = crc.linear_proof(m, crc_next(w))
        if ok or not say.startswith("里面有"):
            return ok, say
        base = ref or crc.shared_net(w, 3 if w == 8 else 5)
        ok, say = crc.linear_proof(base, crc_next(w))
        if not ok:
            return False, "拿来对照的那一份就不对：" + say
        ok, say = Q.same(m, base)
        return ok, "混着别的门，和一份只有异或的网表证明等价，那一份 65 组输入全对".replace("65", str(33 + w)) if ok else say
    return go


def more(w: int) -> dict[str, str]:
    """打磨从哪几份出发，工具就也拿到哪几份：每个起点都写成了 RTL。"""
    caps = next(v for (k, _), v in crc.VARIANTS.items() if k == w)
    return {f"共享，{f'最多 {c} 级' if c else '级数不限'}，第 {s} 份": f"crc32_s{w}_c{c}_{s}" for c in caps for s in (1, 2)}


# 名字: (标题, 顶层, 原来的写法 {说明: 文件}, 换过的结构写成 RTL {说明: 文件}, 检查功能, 比哪几个时间 ps)
STORIES = {
    "sbox": ("AES 的 S 盒", "sbox", {"256 行的表": "sbox_table"}, {f"{n} 个门的公式": f"sbox_{n}" for n in (103, 105, 110, 119, 127, 128, 149, 159, 163)}, every_byte, (900, 1000, 1200, 1400, 1600, 2000, 3000, 100000)),
    "sbox2": ("S 盒和它的反函数，加密解密两用", "sbox2", {"两张表，再二选一": "sbox2_table"}, {"151 个门的公式": "sbox2_151"}, every_byte, (1500, 2000, 2600, 2700, 3000, 4000, 5100, 100000)),
    "crc8": ("CRC-32，一次 8 位", "crc32", {"一位一位地循环": "crc32_loop8", "32 行异或": "crc32_mask8"}, more(8), linear(8), (700, 800, 1000, 1200, 1500, 2000, 100000)),
    "crc32": ("CRC-32，一次 32 位", "crc32", {"一位一位地循环": "crc32_loop32", "32 行异或": "crc32_mask32"}, more(32), linear(32), (1000, 1200, 1500, 1800, 2200, 100000)),
    "mod3": ("x % 3，32 位", "mod3", {"百分号": "mod3_percent", "四进制数字相加": "mod3_digits"}, {"余数的树": "mod3_tree", "两个零、带负号的树": "mod3_signed", "换过编码的链条": "mod3_chain", "换过编码的树": "mod3_codetree"}, mod3.all_inputs, (1100, 1300, 1500, 2000, 3000, 100000)),
    "tick": (f"每 {N} 个周期响一次", "tick", {"往上数": "tick_up", "往下数": "tick_down"}, {"移位寄存器，跳一步": f"tick_lfsr_{N}"}, lambda m: lfsr.whole_ring(m, N), (700, 800, 1000, 1200, 1500, 100000)),
}


def mix(m: dict) -> dict:
    """几个单元，其中几个是异或类的、几个是与非。"""
    base = [C.INFO[c["type"]]["base"] for c in m["cells"].values()]
    return {"cells": len(base), "xor": sum(b.startswith(("xor", "xnor")) for b in base), "nand": sum(b.startswith("nand") for b in base)}


def tool(name: str) -> None:
    title, top, old, new, _, _ = STORIES[name]
    out = {"runs": 0, "sides": {"old": [], "new": []}}
    for side, files in (("old", old), ("new", new)):
        for say, f in files.items():
            rows = T.sweep(f, R + f + ".sv", top, params={"N": N} if name == "tick" and "lfsr" not in f else None)
            out["runs"] += rows[0]["runs"]
            out["sides"][side] += [{"rtl": say, "how": r["how"], "area": round(r["area"], 2), "delay": round(r["delay"], 1), **mix(r["net"])} for r in J.front(rows)]
            small, fast = min(rows, key=lambda r: (r["area"], r["delay"])), min(rows, key=lambda r: r["delay"])
            print(f"{title}｜{say}：{rows[0]['runs']} 次综合，最小 {small['area']:.0f} µm²（{small['delay']:.0f} ps），最快 {fast['delay']:.0f} ps（{fast['area']:.0f} µm²）", flush=True)
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / f"data/{name}.json").write_text(json.dumps(out, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")


def starts(name: str) -> list[tuple]:
    """打磨的起点：(哪一方, 名字, 网表, 目标 ps, 怎样打磨)。old 是从工具的网表接着做，new 是从换过的结构做起。"""
    title, top, old, new, _, _ = STORIES[name]
    aims = [t for t in STORIES[name][5] if t < 100000] + [0]
    out = []
    for side, files in (("old", old), ("new", new)):
        for say, f in files.items():
            if f.startswith(("crc32_s8_", "crc32_s32_")):
                continue                                                   # 就是下面的 direct，换成了 RTL
            rows = T.sweep(f, R + f + ".sv", top, params={"N": N} if name == "tick" and "lfsr" not in f else None)
            if name == "crc32":                                            # 混着别的门的，打磨以后证明不了；只有异或的那些，打磨以后可以和起点比
                rows = [r for r in rows if crc.linear_proof(r["net"], crc_next(32))[0]]
            rows = J.front(rows)
            for t in aims:
                fit = [r for r in rows if not t or r["delay"] <= t * 1.25] or rows[-1:]
                out.append((side, f, min(fit, key=lambda r: r["area"])["net"], t))
    if name == "sbox":
        out += [("new", k, sbox.direct(p), t) for k, (p, both) in sbox.programs().items() if not both for t in aims if t != 900]
    if name in ("crc8", "crc32"):
        w = int(name[3:])
        caps = next(v for (k, _), v in crc.VARIANTS.items() if k == w)
        out += [("new", f"direct{cap}", crc.shared_net(w, cap, s), t) for cap in caps for s in (1, 2) for t in aims]
    if name == "mod3":
        out += [("new", k, m, t) for k, m in {**coding.nets(), **{k: v for k, v in mod3.hand().items() if k in ("node8", "neg6")}}.items() for t in aims]
    return out


def one(job: tuple) -> tuple:
    os.nice(5)
    name, side, frm, m, t, seed = job
    lam = 0.5 if t else 0.0
    if name == "sbox":
        r = Q.whole(m, t, lam, 200_000, seed, proof=False)
    elif name == "tick":
        ring = set(lfsr.best(N)[5]) if side == "new" else set(range(N))
        r = Q.whole(m, t, lam, 100_000, seed, legal=lambda v: v["rst"] or v["q"] in ring, proof=False)
    elif name == "crc32":
        r = Q.blocks(m, t, lam, 1500, 3000, seed, leaves=9, nodes=24, proof=False)
    else:
        r = Q.blocks(m, t, lam, 1200, 3000, seed, leaves=10, nodes=30, proof=False)
    return side, frm, m, r


def polish(name: str, jobs: int = 2, only: str = "") -> None:
    Q.binary(), Q.lib_file()
    right, aims = STORIES[name][4], STORIES[name][5]
    todo = [(name, side, f, m, t, s) for side, f, m, t in starts(name) for s in (1, 2) if only in ("", side)]
    print(len(todo), "次打磨", flush=True)
    rows = []
    with cf.ProcessPoolExecutor(jobs) as ex:
        for side, f, start, m in ex.map(one, todo):
            rows.append({"side": side, "how": f, "area": C.area(m), "delay": J.timing(m), "net": m, "start": start})
    out = HERE / "nets" / name
    out.mkdir(parents=True, exist_ok=True)
    for side in ("old", "new"):
        mine = [r for r in rows if r["side"] == side]
        if not mine:
            continue
        for old in [*out.glob(f"{side}_*.v"), *out.glob(f"ref/{side}_*.v")]:
            old.unlink()
        keep = {}
        for t in aims:
            fit = [r for r in mine if r["delay"] <= t]
            if fit:
                r = min(fit, key=lambda r: (r["area"], r["delay"]))
                keep[id(r)] = r
        for r in keep.values():
            f = f"{side}_{r['how']}_{r['delay']:.0f}"
            ref = {"ref": {**r["start"], "top": "crc32"}} if (name, side) == ("crc32", "old") else {}
            ok, say = right({**r["net"], "top": STORIES[name][1]}, **ref)
            if not ok:
                sys.exit(f"{name} {side} {r['how']}：{say}")
            C.write({**r["net"], "top": STORIES[name][1]}, out / f"{f}.v")
            if ref:
                C.write(ref["ref"], out / "ref" / f"{f}.v")                # 打磨的起点也存一份，以后重新证明要用
            print(f"  {f:<36}{r['area']:>7.0f} µm²{r['delay']:>7.0f} ps  {say}", flush=True)


def load(name: str) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {"old": [], "new": []}
    for f in sorted((HERE / "nets" / name).glob("*.v")):
        m = C.read(f, STORIES[name][1])
        ref = f.parent / "ref" / f.name
        out[f.name.split("_")[0]].append({"file": f.name, "net": m, "area": C.area(m), "delay": J.timing(m), "ref": {"ref": C.read(ref, STORIES[name][1])} if ref.exists() else {}})
    return out


def at(rows: list[dict], t: float) -> dict | None:
    fit = [r for r in rows if r["delay"] <= t]
    return min(fit, key=lambda r: r["area"]) if fit else None


def score(name: str) -> tuple[list[dict], dict[str, int]]:
    """每个时间限制一行：四方各自最小的面积。还有每种检查的说法，各有几份网表。"""
    d = json.loads((HERE / f"data/{name}.json").read_text(encoding="utf-8"))
    mine, how = load(name), {}
    for r in mine["old"] + mine["new"]:
        ok, say = STORIES[name][4](r["net"], **r["ref"])
        if not ok:
            sys.exit(f"FAIL  nets/{name}/{r['file']}：{say}")
        how[say] = how.get(say, 0) + 1
    cols = {"tool_old": d["sides"]["old"], "pol_old": mine["old"], "tool_new": d["sides"]["new"], "pol_new": mine["new"]}
    return [{"t": t, **{k: at(v, t) for k, v in cols.items()}} for t in STORIES[name][5]], how


def points(name: str) -> None:
    """给画图的程序用：四方各自的前沿，JSON。"""
    d, mine = json.loads((HERE / f"data/{name}.json").read_text(encoding="utf-8")), load(name)
    cut = lambda rows: [[round(r["delay"]), round(r["area"], 1)] for r in J.front(rows)]
    print(json.dumps({"tool_old": cut(d["sides"]["old"]), "pol_old": cut(mine["old"]), "tool_new": cut(d["sides"]["new"]), "pol_new": cut(mine["new"])}))


def show(name: str) -> None:
    title = STORIES[name][0]
    d = json.loads((HERE / f"data/{name}.json").read_text(encoding="utf-8"))
    rows, how = score(name)
    some = {k for r in rows for k, v in r.items() if v}                       # 有一栏全是空的，说明这一方没有拿去打磨
    print(f"{title}。面积 µm² @ 延迟 ps，没有算连线（— 做不到" + ("" if len(some) == 5 else "，· 没有做") + "）")
    last = "pol_new" if "pol_new" in some else "tool_new"
    print("  时间以内   原来的写法→工具  …→打磨      换过的结构→工具  …→打磨      " + ("末列比首列" if last == "pol_new" else "第三列比首列"))
    cell = lambda r, k: f"{r['area']:>5.0f} @{r['delay']:<6.0f}" if r else "    —       " if k in some else "    ·       "
    for r in rows:
        if not any(v for k, v in r.items() if k != "t"):
            continue                                                              # 哪一方都赶不上
        a, b = r["tool_old"], r[last]
        gain = f"{100 * (b['area'] / a['area'] - 1):+.0f}%" if a and b else ""
        print((f"  {'∞' if r['t'] == 100000 else r['t']:>7}   " + "  ".join(f"{cell(r[k], k):<14}" for k in ("tool_old", "pol_old", "tool_new", "pol_new")) + f"  {gain:>5}").rstrip())
    r = next((r for r in rows if r["t"] == {"sbox": 1600, "crc32": 1200}.get(name)), None)
    if r:
        print(f"  {r['t']} 那一行用了几个单元，其中几个异或、几个与非：")
        for k, say in (("tool_old", "原来的写法→工具"), ("pol_old", "　　　　　→打磨"), ("tool_new", "换过的结构→工具"), ("pol_new", "　　　　　→打磨")):
            a = mix(r[k]["net"]) if "net" in r[k] else r[k]
            print(f"    {say}　{a['cells']:>4} {a['xor']:>5} {a['nand']:>5}")
    print(f"工具一方共 {d['runs']} 次综合。" + (f"nets/{name}/ 里的 {sum(how.values())} 份网表刚才又检查了一遍：" if how else ""))
    for say, n in how.items():
        print(f"  {n} 份：{say}")


def main() -> int:
    a = sys.argv[1:]
    if len(a) < 2 or a[1] not in STORIES or a[0] not in ("show", "points", "tool", "polish"):
        sys.exit(__doc__)
    if a[0] == "tool":
        tool(a[1])
    elif a[0] == "polish":
        polish(a[1], int(a[2]) if len(a) > 2 else 2, a[3] if len(a) > 3 else "")
    else:
        {"show": show, "points": points}[a[0]](a[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
