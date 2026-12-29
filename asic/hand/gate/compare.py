"""几块电路，几方比：工具从 RTL 综合、工具拿到同样的结构、再替它点几个名或者分几块、手工搭。都没有算连线。

    python3 compare.py adder | shift | branch | alu_core | mul | eq | lt      重新比一遍，十分钟到两个小时；结果写进 data/，赢的网表写进 nets/
    python3 compare.py show adder                                             打印上一次的结果
    python3 compare.py cells shift 1500                                       各方在这个目标延迟下的赢家用了哪些单元
    python3 compare.py more adder K9 E1                                       表已经有了，工具这边再加几种配方：只跑新的，比原来好的才换上
    python3 compare.py also adder skip3                                       再加几种结构：手工的参加比赛，写成式子的同时交给工具
    python3 compare.py join lt ../../../second/asic/hand/gate                 同一张表在另一台机器上也跑过：每一格取小的那一份

每一方有几十到几千份网表：配方、加法器的种类、目标延迟各不相同。每份都用同一个程序（tune.py）调到同一串目标延迟，再取最小的。
手工的先跑。它在哪个目标上赢了，用的是哪种结构，这种结构就自动写成式子交给工具，不靠人记着去抄名单：漏掉一种，手工的就会显得比实际能干。
alu_core 的到达时间照处理器里的样子：操作码比操作数早到 1.1 ns 以上（context.py 量的）。别的电路，所有输入同时到。
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import adders as A  # noqa: E402
import alu_hand as H  # noqa: E402
import bench as B  # noqa: E402
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import mine  # noqa: E402
import mult as M  # noqa: E402
import pieces as Q  # noqa: E402
import prefix as P  # noqa: E402
import rival as R  # noqa: E402
import search as S  # noqa: E402
import torl  # noqa: E402

RTL, PKG, DATA, NETS = "asic/hand/gate/rtl/", "cpu/common/alu_pkg.sv", HERE / "data", HERE / "nets"
LEAN = [PKG, RTL + "alu_ctl.sv", RTL + "alu_lean.sv"]
LOOSE = 100_000                                                       # 100 ns，等于说“多慢都行”
PER_BIT = r"gn\d+$|bit0_c$|bit\d+_n$"                                  # 每一位的那只与非门：半和要借它的输出

def found(block: str) -> dict:
    """search.py 找到的进位网络，存在 data/found_<block>.json。"""
    f = DATA / f"found_{block}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def found_net(k: str) -> dict:
    """search.py 找到的加法器，连同它调好的大小号。从最小号重新调，不一定回得到那里。"""
    return C.read(NETS / "found" / f"adder_{k}.v", "add32")


def add_hand() -> dict:
    out = {"一串 fa": A.ripple(), "一串五门": A.ripple(32, "gates")}
    out |= {k: A.tree(P.named(k, 32)) for k in ("ripple", "bk", "sklansky", "ks", "hc", "skip2", "skip3", "skip4", "sk2", "sk4")}
    out |= {f"{k}，反相器分开": A.tree(P.named(k, 32), merge=False) for k in ("sklansky", "ks", "hc", "sk2")}
    out |= {f"{k}，重新调": A.tree(**S.unpack(r), merge=False) for k, r in found("adder").items()}
    out |= {f"低 {k} 位 fa": A.tree(P.named("ripple", 32 - k), low=k) for k in range(2, 31, 2)}
    out |= {f"低 {k} 位五门，{n}": A.tree(P.named(n, 32 - k), low=k, cell="gates") for k in range(3, 31, 3) for n in ("ripple", "bk", "skip4")}
    return out | {f"找到的 {k}": found_net(k) for k in found("adder")}


def alu_hands() -> dict:
    """进位网络：书上的几种，加上给加法器找到的、给 ALU 自己找到的；译码器有省面积和图快两份。"""
    nets = {k: (P.named(k, 32), None) for k in ("ripple", "bk", "sk2", "sklansky", "ks", "hc", "skip4", "skip2")}
    for block in ("adder", "alu"):
        for k, r in found(block).items():
            nets[f"找到的 {k}"] = (S.unpack(r)["nodes"], S.unpack(r)["pol"])
    out = {k: H.alu(n, pol=p, ctl=H.control()) for k, (n, p) in nets.items()}
    quick = {k: v for k, v in nets.items() if k not in ("ripple", "skip4", "skip2")}
    return out | {f"{k}，快译码{'' if merge else '，反相器分开'}": H.alu(n, pol=p, ctl=H.control(True), merge=merge) for k, (n, p) in quick.items() for merge in (True, False)} | {f"找到的 ALU {f.stem[4:]}": C.read(f, "alu") for f in sorted((NETS / "found").glob("alu_*.v"))}


def mul_hands() -> dict:
    out = {}
    for kind in ("plain", "booth"):
        for single in (6, 10):
            for k in ("bk", "sk2", "skip4"):
                out[f"{kind} {k} 低 {single} 列"] = M.multiplier(kind, P.named(k, 64 - single), single=single)
    return out


def mul_proof(how: str, sized: dict) -> str | None:
    """原来那份用代数证明，调过大小号的这份再和它逐个门对。返回 None 表示证明了。"""
    import algebra
    if how not in _proven:
        m = mul_hands()[how]
        ok, say = algebra.prove(m, how.startswith("plain"))
        _proven[how] = (m, None if ok else say)
    m, bad = _proven[how]
    return bad or algebra.resized(m, sized)


_proven: dict[str, tuple] = {}


def op_early(m: dict) -> dict:
    return {b: -1100.0 for b in m["ports"]["op"]["bits"]}


def alu_part(m: dict):
    """ALU 分三块：译码、移位器（最后一排往回能走到的门）、其余。"""
    drv = {b[0]: i for i, c in m["cells"].items() for q, b in c["connections"].items() if q in C.OUTS[C.INFO[c["type"]]["short"]]}
    seen, todo = set(), [i for i in m["cells"] if i.startswith("out")]
    while todo:
        if (i := todo.pop()) not in seen and not i.startswith("ctl"):
            seen.add(i)
            c = m["cells"][i]
            todo += [drv[b[0]] for q, b in c["connections"].items() if q in C.INS[C.INFO[c["type"]]["short"]] and b[0] in drv]
    return lambda i: "ctl" if i.startswith("ctl") else "sh" if i in seen else "ar"


def shift_hands() -> dict:
    return {f"{name}{'，最后一排同相' if merge else ''}": Q.shift32(order, merge) for name, order in (("大步在前", (4, 3, 2, 1, 0)), ("小步在前", (0, 1, 2, 3, 4))) for merge in (False, True)}


# src：普通的 RTL，一方可以有几种写法。third：不管赢没赢都要交给工具的结构，手工的赢家另外自动加上。
# named：只点名这几种单元；pick：只点名实例名对得上的那几个门；parts：分块。各自成为工具的一方，见 sources。
BLOCKS = {
    "adder": {"top": "add32", "src": {"工具，+": [[RTL + "add32.sv"]]}, "hand": add_hand, "spec": lambda v: {"s": v["a"] + v["b"]}, "fronts": ("", "sklansky", "ks", "hc", "rca"), "aims": (700, 1000, 1400, 2500, LOOSE),
              "targets": (850, 900, 950, 1000, 1100, 1200, 1400, 1700, 2000, 2500, 3000, 4000, 6000, 9000, 12500), "moves": 1_000_000, "third": ("ripple", "bk", "sklansky", "ks", "hc", "sk2"), "pick": ("工具，每位点名一只与非门", PER_BIT)},
    "shift": {"top": "shift32", "src": {"工具，三个运算符": [[RTL + "shift32.sv"]], "工具，一个移位器": [[RTL + "shift32_rev.sv"]], "工具，点名六只反相器": [[RTL + "shift32_inv.sv"], [RTL + "shift32_inv.sv", "SMALL_FIRST=1"]]},
              "hand": shift_hands, "spec": Q.shift_spec, "fronts": ("",), "aims": (600, 1200, 2500, LOOSE), "targets": (700, 800, 900, 1000, 1200, 1500, 2000, 3000, 5000), "moves": 1_000_000, "third": ("大步在前", "小步在前")},
    "branch": {"top": "branch", "src": {"工具，三个比较": [[RTL + "branch.sv"]], "工具，一次减法": [[RTL + "branch_one.sv"]]}, "hand": lambda: {f"{k}{'，快的收尾' if fast else ''}": Q.branch(P.named(k, 16), fast) for k in ("bk", "sklansky", "skip4", "ripple") for fast in (False, True)}, "spec": Q.branch_spec,
               "fronts": ("", "ks", "sklansky"), "aims": (500, 900, 2000, LOOSE), "targets": (600, 700, 800, 900, 1000, 1200, 1500, 2000, 3000, 5000), "moves": 1_000_000, "third": ("bk", "bk，快的收尾")},
    "alu_core": {"top": "alu", "arrive": op_early, "src": {"工具，课程的 RTL": [[PKG, "cpu/common/alu.sv"]], "工具，瘦身的 RTL": [[PKG, "asic/sol/slimalu.sv"]]}, "hand": alu_hands, "spec": H.spec, "fronts": ("", "sklansky", "ks", "hc", "rca"),
            "aims": (800, 1500, 3000, LOOSE), "targets": (1200, 1300, 1400, 1500, 1600, 1800, 2000, 2500, 3000, 4000), "moves": 1_500_000, "third": ("bk", "sk2", "找到的 1100"), "parts": ("工具，分三块", alu_part, {"alu_ctl": ("C9", "speed"), "alu_sh": ("K5", "K5")}, r"gn\d")},
    "mul": {"top": "mul32", "src": {"工具，x * y": [[RTL + "mul32.sv"]]}, "hand": mul_hands, "spec": M.spec, "fronts": ("", "booth", "fa", "booth+fa", "booth+fa+ks", "ks"), "aims": (2500, 6000, LOOSE),
            "targets": (3000, 3500, 4000, 5000, 6000, 8000, 10000), "moves": 2_500_000, "third": ("booth sk2 低 10 列", "booth bk 低 10 列", "booth bk 低 6 列", "plain bk 低 10 列"), "named": ("工具，只点名全加器", ("fa", "ha"))},
}
for _k, _spec in (("eq", lambda v: {"eq": int(v["a"] == v["b"])}), ("lt", lambda v: {"lt": int(v["a"] < v["b"])})):
    BLOCKS[_k] = {"top": f"{_k}32", "src": {"工具，一个运算符": [[RTL + f"{_k}32.sv"]]}, "hand": lambda k=_k: {"参考答案": mine.load(f"{k}32", "sol"), **({"一位一位": Q.lt_by_bits()} if k == "lt" else {})}, "spec": _spec, "fronts": ("", "ks", "sklansky") if _k == "lt" else ("",),
                  "aims": (300, 700, 1500, LOOSE), "targets": (400, 500, 600, 700, 800, 1000, 1200, 1500, 2000, 3000), "moves": 600_000, "third": ("参考答案", "一位一位")}


def rtl_of(b: dict) -> list[str]:
    """拿来证明的那份 RTL：第一方的第一种写法。"""
    return next(iter(b["src"].values()))[0]


def sources(b: dict, hand: dict, third: list[str]) -> list[dict]:
    """工具要综合的每一样东西：哪一方、怎么称呼、哪些文件、几种前半段、分不分块。"""
    here = lambda text, name: [os.path.relpath(torl.save(text, HERE / "build" / "rtl" / f"{b['top']}_{name}.sv"), C.ROOT)]       # noqa: E731
    out = [{"side": s, "name": " ".join(x for x in v if "=" in x), "files": [x for x in v if "=" not in x], "params": dict(x.split("=") for x in v if "=" in x), "fronts": b["fronts"]} for s, vs in b["src"].items() for v in vs]
    for i, k in enumerate(third):
        out.append({"side": "工具，同样的结构", "name": k, "files": here(torl.rtl(hand[k], b["top"]), f"eq{i}")})
    if "named" in b:
        out += [{"side": b["named"][0], "name": k, "files": here(torl.rtl(hand[k], b["top"], b["named"][1]), f"named{i}")} for i, k in enumerate(third)]
    if "pick" in b:
        out += [{"side": b["pick"][0], "name": k, "files": here(torl.rtl(hand[k], b["top"], pick=b["pick"][1]), f"pick{i}")} for i, k in enumerate(third)]
    if "parts" in b:
        side, part, fixed, pick = b["parts"]
        for i, k in enumerate(third):
            for tag, name in (("", ""), (pick, "，每位点名一只与非门")):
                text, mods = torl.blocks(hand[k], b["top"], part(hand[k]), tag)
                quick = "快译码" in k                                       # 每一块的配方：译码和移位器各用一种固定的，其余那一块把全部配方试一遍
                out.append({"side": side, "name": k + name, "files": here(text, f"part{i}{'n' if tag else ''}"), "blocks": mods, "recipe": lambda r, mods=mods, quick=quick: "/".join(fixed[x][quick] if x in fixed else r for x in mods)})
        for tree in (0, 1, 2):                                              # 同样的想法写成给人看的 RTL，三种进位树
            for ctl in fixed["alu_ctl"]:
                out.append({"side": side, "name": f"alu_lean.sv TREE={tree}", "files": LEAN, "params": {"TREE": str(tree)}, "blocks": ("alu_ctl", "lean_shift", "*lean_arith*"), "recipe": lambda r, ctl=ctl: f"{ctl}/K5/{r}"})
    return out


def _synth(a):
    os.nice(10)
    side, name, top, f, r, t, files, kw = a
    how = " ".join(x for x in (f, r, str(t), name) if x)
    try:
        m = R.synth(name, files, top, f, r, t, **kw)
        return side, how, B.pack(m), (round(C.area(m), 2), len(m["cells"]), round(J.timing(m), 1))
    except Exception as e:                                                  # noqa: BLE001
        return side, how, repr(e)[:200], None


def netlist(block: str, r: dict, names: list[str]) -> Path:
    """上一次的赢家存在哪里。"""
    return NETS / f"{block}_hand_{r['target']:.0f}.v" if r["side"] == "手工" else HERE / "build" / "best" / f"{block}_tool{names.index(r['side'])}_{r['target']:.0f}.v"


def compare(block: str, more: tuple = (), also: tuple = ()) -> None:
    """表已经有了，再加一点，别的成绩沿用 data/ 和网表文件里的。more：工具这边加这几种配方；also：加这几种结构，手工的参加比赛，写成式子的同时交给工具，两边一起加。"""
    b, t0 = BLOCKS[block], time.time()
    hand = b["hand"]()
    t = B.Table(b["targets"], quick=b["moves"] / 8, near=0.03, moves=b["moves"], arrive_of=b.get("arrive"))
    check = lambda m: "；".join(C.faults(m)) or J.check(m, b["spec"], n=1500)          # 两个门推同一根线，仿真看不出来，要另外查
    old = json.loads((DATA / f"{block}.json").read_text(encoding="utf-8")) if more or also else None
    if old:
        names = list(dict.fromkeys(r["side"] for r in old["rows"]))
        for r in old["rows"]:
            t.best.setdefault(r["side"], {})[r["target"]] = {**r, "net": C.read(netlist(block, r, names), b["top"])}
        t.tried = dict(old["different"])
        if also:
            t.add("手工", {k: hand[k] for k in also}, check=check)
        mine_ = t.best.pop("手工")
    else:
        t.add("手工", hand, check=check)
        mine_ = t.best.pop("手工")
    third = list(also) or list(dict.fromkeys(old["structures"] if old else [*(k for k in b["third"] if k in hand), *(r["how"] for r in mine_.values())]))
    print("交给工具的结构：" + "，".join(third), flush=True)
    todo = [s for s in sources(b, hand, third) if not also or any(s["name"].startswith(k) for k in also)]
    jobs = []
    for s in todo:
        kw = {k: s[k] for k in ("blocks", "params") if s.get(k)}
        for f in s.get("fronts", ("",)):
            for r in more or R.RECIPES:
                jobs += [(s["side"], s["name"], b["top"], f, s.get("recipe", str)(r), x, s["files"], kw) for x in (b["aims"] if r not in R.NO_TARGET else (1000,))]
    nets, runs, failed = {}, {}, 0
    for side, how, m, key in B.work(_synth, jobs):
        runs[side] = runs.get(side, 0) + 1
        if isinstance(m, str):
            failed += 1
            print(f"  {side} {how}：{m}", flush=True)
        else:
            nets.setdefault(side, {}).setdefault(key, (how, m))
    print(f"综合 {len(jobs)} 次，{failed} 次没有做成，{time.time() - t0:.0f} 秒", flush=True)
    for s in dict.fromkeys(x["side"] for x in todo):
        t.add(s, dict(nets[s].values()), check=check)
        print(f"  {s}：{time.time() - t0:.0f} 秒", flush=True)
    t.best["手工"], runs["手工"] = mine_, len(hand)                            # 手工的放在最后一栏
    if old:
        runs = {s: old["runs"].get(s, 0) + (len(also) if s == "手工" else runs.get(s, 0)) for s in t.best}
    if block == "mul":                                                      # 乘法器太大，SAT 证不动：手工的用代数证，工具的只随机测过
        for r in t.best["手工"].values():
            if say := mul_proof(r["how"], r["net"]):
                raise SystemExit(f"手工 {r['how']}：{say}")
        print(f"手工的 {len(t.best['手工'])} 份赢家都证明了；工具的只随机测过", flush=True)
    else:
        for s, best in t.best.items():
            for r in best.values():
                ok, say = J.prove(r["net"], rtl_of(b), b["top"])
                if not ok:
                    raise SystemExit(f"{s} {r['how']}：{say}")
        print(f"{sum(map(len, t.best.values()))} 份赢家都和 RTL 证明等价", flush=True)
    t.power()
    DATA.mkdir(exist_ok=True)
    NETS.mkdir(exist_ok=True)
    rows = t.rows()
    out = {"block": block, "runs": runs, "different": {s: t.tried[s] for s in t.best}, "structures": [*(old["structures"] if also else []), *third], "rows": [{k: round(v, 2) if isinstance(v, float) else v for k, v in r.items()} for r in rows]}
    (DATA / f"{block}.json").write_text(json.dumps(out, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    for s, best in t.best.items():
        for target, r in best.items():
            C.write(r["net"], netlist(block, {"side": s, "target": target}, list(t.best)))
    kinds(block)
    show(block)
    print(f"用了 {time.time() - t0:.0f} 秒")


def join(block: str, other: Path) -> None:
    """同一个版本的 ABC，在两种系统上编译出来，做出的网表会差一点，谁也不总是更好。每一格取小的那一份；差不到千分之五的不换，已经布过线的网表就还是赢家。"""
    f, b = DATA / f"{block}.json", BLOCKS[block]
    d, x = (json.loads(p.read_text(encoding="utf-8")) for p in (f, other / "data" / f.name))
    names = list(d["runs"])
    assert names == list(x["runs"]), "两张表比的不是同样几方"
    mine_, n = {(r["side"], r["target"]): r for r in d["rows"]}, 0
    for r in x["rows"]:
        k = (r["side"], r["target"])
        if k in mine_ and r["area"] > 0.995 * mine_[k]["area"]:
            continue
        to = netlist(block, r, names)
        m = C.read(other / to.relative_to(HERE), b["top"])
        ok, say = J.prove(m, rtl_of(b), b["top"])
        assert ok and not C.faults(m) and abs(C.area(m) - r["area"]) < 0.01, f"{k}：{say}"
        C.write(m, to)
        mine_[k], n = r, n + 1
    d["rows"] = sorted(mine_.values(), key=lambda r: (names.index(r["side"]), r["target"]))
    d["structures"] = list(dict.fromkeys([*d["structures"], *x["structures"]]))
    d["machines"] = 2
    f.write_text(json.dumps(d, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(f"换上 {n} 份，每份都重新证明过")
    kinds(block)
    show(block)


def kinds(block: str) -> None:
    """每个赢家用了哪几种单元，记进 data/：工具的网表不进仓库，读者从这里看。"""
    f = DATA / f"{block}.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    names = list(dict.fromkeys(r["side"] for r in d["rows"]))
    for r in d["rows"]:
        net = netlist(block, r, names)
        n: dict[str, int] = {}
        for k, v in C.count(C.read(net, BLOCKS[block]["top"])).items():
            n[k.rsplit("_", 1)[0]] = n.get(k.rsplit("_", 1)[0], 0) + v
        r["kinds"] = dict(sorted(n.items(), key=lambda x: -x[1])[:8])
    f.write_text(json.dumps(d, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")


def cells(block: str, target: float) -> None:
    d = json.loads((DATA / f"{block}.json").read_text(encoding="utf-8"))
    for r in d["rows"]:
        if r["target"] == target:
            print(f"{r['side']}，{r['cells']} 个单元，{r['area']:.0f} µm²\n    " + "，".join(f"{k} {v}" for k, v in r["kinds"].items()))


def show(block: str) -> None:
    d = json.loads((DATA / f"{block}.json").read_text(encoding="utf-8"))
    sides = list(dict.fromkeys(r["side"] for r in d["rows"]))
    wide = lambda x, n: x + " " * (n - sum(2 if ord(c) > 0x2e80 else 1 for c in x))
    at = sorted({r["target"] for r in d["rows"]})
    got = {(r["side"], r["target"]): r for r in d["rows"]}
    for k, s in enumerate(sides):
        print(f"{'ABCDEF'[k]}  {wide(s, 24)}跑了 {d['runs'].get(s, 0):>3} 次，{d['different'][s]:>3} 份不同的网表" + ("，两台机器各跑一遍，取小的" if d.get("machines") and s != "手工" else ""))
    print("\n面积 µm²\n目标 ps" + "".join(f"{'ABCDEF'[k]:>9}" for k in range(len(sides))) + "    手工比最好的工具")
    for t in at:
        best = min((got[s, t]["area"] for s in sides[:-1] if (s, t) in got), default=None)
        hand = got.get((sides[-1], t))
        print(f"{t:>7.0f}" + "".join(f"{got[s, t]['area']:>9.0f}" if (s, t) in got else f"{'—':>9}" for s in sides) + (f"{100 * (hand['area'] / best - 1):>+12.0f}%" if best and hand else ""))
    mid = [t for t in at if all((s, t) in got for s in sides)]
    if block == "mul":
        print("功耗要算上毛刺才有意义，见 make run-power_mul")
    elif mid:
        t = mid[len(mid) // 2]
        print(f"功耗，{t:.0f} ps 的那一行，每个输入平均五个周期翻一次，不算毛刺：" + "，".join(f"{'ABCDEF'[k]} {got[s, t]['power']:.0f} µW" for k, s in enumerate(sides)))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["show"] and len(a) == 2 and a[1] in BLOCKS:
        show(a[1])
    elif a[:1] == ["cells"] and len(a) == 3 and a[1] in BLOCKS:
        cells(a[1], float(a[2]))
    elif a[:1] == ["kinds"] and len(a) == 2 and a[1] in BLOCKS:
        kinds(a[1])
    elif a[:1] == ["more"] and len(a) > 2 and a[1] in BLOCKS and all(r in R.RECIPES for r in a[2:]):
        compare(a[1], tuple(a[2:]))
    elif a[:1] == ["also"] and len(a) > 2 and a[1] in BLOCKS:
        compare(a[1], also=tuple(a[2:]))
    elif a[:1] == ["join"] and len(a) == 3 and a[1] in BLOCKS and a[1] != "mul":
        join(a[1], Path(a[2]).resolve())
    elif len(a) == 1 and a[0] in BLOCKS:
        compare(a[0])
    else:
        sys.exit(__doc__)
