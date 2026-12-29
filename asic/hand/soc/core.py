"""手工做一颗核（或者整台小计算机）：从网表到布完线、查完规则。每一步做完都报一次数。

    python3 core.py make 名字 [rows=88] [net=rtl2+rf+alu+cnt:ll_a1] [选项=值 …] [route]
    python3 core.py make 名字 soc rows=44 sites=1110 …       整台小计算机
    python3 core.py route 名字 [线程数]                       接着布线、DRC、LVS、九个 corner
    python3 core.py antenna 名字 [线程数]                     线已经布完，只补天线，再把后面的检查重做一遍
    python3 core.py shuffle [名字]                            把做好的核打散，再摆回来（不用版图工具）
    python3 core.py check 名字 [quick]                        等价、门级并排跑、写脉冲在九个 corner 下的余量

选项（括号里是默认值）：
    rows、sites (496)   核心区多少行、每行多少格：芯片多大由我们说了算，不是由占用率算出来的
    plan (1)            1：寄存器堆用排好的阵列；0：所有单元都从工具摆的位置出发
    T (20)              周期，ns；存储器和引脚按周期的几成分，跟着一起变
    lim (1.0)           ss 下一个门的输出边沿最慢多少 ns；越松，单元越小
    hold (0.12)         hold 修到留多少余量，ns；后面几遍照全局布线再修到 hold2 (0.11)。流程要的是 0.1，这里要得一样多
    push (0.04)         修 setup 时把周期说短几成
    weight (1)          要不要给余量小的线加权
    mids (4)            时钟树中间那一级几个缓冲器：2 个大的，或者 4 个小的（每根线带得轻，不超过流程的 0.2 pF）
    skew (1)            1：每一组时钟各有各的到达时间；0：全用同一种门控单元，不管先后；2：算出来的先后，结果更差
    pad (1)             脚多的几种单元，左右各空一格
    size (1)            要不要自己重挑每个单元的大小
    pins (3)、cap (7)   引脚太挤的罚款：每 10 格里超过 cap 个，超出的个数平方乘 pins，µm
"""
from __future__ import annotations

import json
import os
import pickle
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "asic/hand/lib"), str(ROOT / "tools")]
import flow as F  # noqa: E402
import hand as H  # noqa: E402
import nets  # noqa: E402
import soc  # noqa: E402

NET = "rtl2+rf+alu+cnt:ll_a1"
# 每一组触发器的时钟想在 ff 下拖多久（ns）、一个门控单元最多带多少 fF。数据从一级流到下一级：收的那一级早一点到，hold 就好过；
# 慢的路（取指地址 pc 出发的）早一点出发，setup 就多一点
SKEW = {"u_pc_en": (0.17, 45), "u_csr": (0.18, 55), "exmem_v": (0.42, 90), "idex_v": (0.25, 60),
        "ifid_v": (0.31, 60), "u_ifid": (0.37, 80), "free": (0.17, 40)}
# 试过再聪明一点（skew=2）：把每两组之间最长、最短的路都量出来，让一个小程序去找最省的先后，时钟迎着数据走，IF/ID 最晚，往后一级比一级早。
# 只看 ff，算出来能少补三成；真的做出来反而多：要晚就得在时钟上加缓冲器，到了 ss 下它们又把先后拉开到 2.7 倍，那一头也要补
PLAN = {"u_pc_en": (0.34, 60), "u_csr": (0.25, 60), "exmem_v": (0.31, 70), "idex_v": (0.34, 70), "ifid_v": (0.45, 80), "u_ifid": (0.55, 95), "free": (0.37, 80)}
# 布线布不通的地方查下来，都在这几种单元旁边：六七只脚挤在七八格里。左右各空一格。
# a222oi 要空两格：旁路的选择器全是它，一列一列叠在寄存器堆下面，三根选择线从每一个身上穿过；只空一格，最后十几处冲突全在这里，解不开
PAD = {**dict.fromkeys(("a311oi_1", "a221o_1", "o32ai_1", "a22o_1", "mux2i_1", "a22oi_1"), 1), "a222oi_1": 2}


def make(name: str, o: dict, is_soc: bool = False) -> dict:
    t0 = time.time()
    rows, sites = int(o.get("rows", 44 if is_soc else 88)), int(o.get("sites", 1110 if is_soc else 496))
    net = o.get("net", NET)
    say = lambda *a: print(f"[{time.time() - t0:5.0f} 秒]", *a, flush=True)
    K = {"fanout": 100, "max_tran": o.get("tran", 0.75), "push": o.get("push", 0.04 if not is_soc else 0.02), "slew_margin": 0, "cap_margin": 0, "wire_rc": (1.9e-4, 1.4e-3)}
    short = lambda r: "  ".join(f"{k[6:]} {r[k]:+.2f}" for k in ("after.setup.ss", "after.hold.ff", "after.hold.ss") if k in r)
    rf = "u_cpu.u_core.u_regs.rf." if is_soc else "u_core.u_regs.rf."
    if is_soc:
        q = soc.plan(rows, sites, gap=o.get("gap", 5), top=o.get("top", 14), s0=int(o.get("s0", 0)), r0=int(o["r0"]) if "r0" in o else None, mirror=bool(o.get("mirror", 1)), upside=bool(o.get("up", 0)))
        k = soc.knobs(q)
        net = "soc/" + net
    elif o.get("plan", 1):
        q = H.rf_plan(rows, sites)
        y0, y1 = (H.MY + q["r0"]) * H.ROW, (2 * H.MY + rows) * H.ROW
        k = {"pins_avoid": ["top:*", f"left:{y0:.0f}-{y1:.0f}", f"right:{y0:.0f}-{y1:.0f}"]}       # 引脚不放在寄存器堆旁边：从那里进来的线都要横穿阵列，阵列里没有空地
    else:
        q, k = None, {"die": ((sites + 2 * H.MX) * H.SITE, (rows + 2 * H.MY) * H.ROW)}
    if o.get("T"):
        k["period"] = o["T"]
    if "+rf" in net:
        k["sdc"] = H.rf_sdc(rf)
    c = H.Chip.start(name + "_gpl", str(nets.path(net)), plan=q, **k)
    c.pad = PAD if o.get("pad", 1) else {}
    c.crowd = (o.get("pins", 3.0), o.get("cap", 7.0))
    say(f"起草：{len(c.m['cells']):,} 个单元，{c.area():,.0f} µm²，占 {c.filling():.1%}，线 {c.wire() / 1000:.1f} mm")
    r = c.clock_tree(tune={0: {}, 1: SKEW, 2: PLAN}[int(o.get("skew", 1))], mids=int(o.get("mids", 4)), mid="clkbuf_4" if o.get("mids", 4) > 2 else "clkbuf_8")
    say(f"时钟树：拆掉 {r['removed']} 个，种下 {r['leaves']} 片叶子")
    say("搜索：线 {:.1f} → {:.1f} mm".format(*(x / 1000 for x in c.refine(moves=8_000_000, t0=8, seed=int(o.get("seed", 1))))))
    if o.get("size", 1):
        say("挑大小：", c.size_all(lim=o.get("lim", 1.0), tag="s"), f"占 {c.filling():.1%}")
        c.refine(moves=5_000_000, t0=2, window=30)
    if o.get("skew", 1) == 2:
        t = c.retune(PLAN)
        c.refine(moves=2_000_000, t0=1, window=30)
        say(f"照摆好以后的负载重挑时钟叶子：{sum(n for *_, n in t.values())} 处加了缓冲器，和想要的最多差 {max(abs(a - b) for a, b, _ in t.values()):.2f} ns")
    c = c.repair(f"{name}_r0", ["setup"], **K)
    c.refine(moves=3_000_000, t0=1.5, window=30)
    say(f"工具修 setup：{short(c.report)}")
    if o.get("weight", 1):
        n = c.urgent(f"{name}_w", room=o.get("room", 2.5), **K)
        c.refine(moves=5_000_000, t0=1.5, window=30)
        say(f"加权的线 {n} 根，加权以前 {short(c.report)}")
    if o.get("size", 1):                                       # 挑大小是在引脚和单元都还会动的时候做的，现在再查一遍：只许换大，不许换小
        say("再查一遍大小：", c.size_all(lim=o.get("lim", 1.0) + 0.1, shrink=False, tag="z"))
        c.refine(moves=2_000_000, t0=0.5, window=30)
    for turn, margin in enumerate((o.get("hold", 0.12), *(o.get("hold2", 0.11) for _ in range(5)))):
        put = c.fix_hold(f"{name}_r{turn + 1}", margin=margin, by_routes=turn > 0, **K)          # 第一遍按半周长估，后面照全局布线走的路估，补到一处也不缺为止，最多六遍
        say(f"补 hold：{put}，补以前 {short(c.report)}")
        if not put:
            break
        c.refine(moves=5_000_000 if turn == 0 else 2_000_000, t0=1.5 if turn == 0 else 0.5, window=30)
        if o.get("size", 1):                                   # 补 hold 会把别的单元挤开，线变长，边沿又慢了：两样轮着修，修到谁也没有事做
            z = c.size_all(lim=o.get("lim", 1.0) + 0.1, shrink=False, tag=f"y{turn}x")
            if z["up"] or z["buf"] or z["in"]:
                c.refine(moves=1_000_000, t0=0.3, window=20)
                say(f"再查大小：换大 {z['up']} 个，加 {z['buf'] + z['in']} 个缓冲器")
    say(f"线 {c.wire() / 1000:.1f} mm，占 {c.filling():.1%}，引脚超出 {c.crowded[0]:.0f} 个，最挤的 10 格有 {c.crowded[1]:.0f} 个")
    with open(F.OUT / f"{name}.pickle", "wb") as f:
        pickle.dump(c, f)
    case = c.case(name, **{**K, "push": 0}, repair_timing=False, allow_congestion=True, grt_iters=20)
    r = F.place(case)
    print(F.HEAD)
    print(F.line(r), flush=True)
    if "error" not in r:                                       # 布线要一个小时：电路变了的，现在就拦下来
        import verify
        ok, msg = verify.lec(F.OUT / f"{name}_gpl" / "from.v", F.folder(case) / "placed.v")
        say(("PASS  " if ok else "FAIL  ") + "和综合完的网表等价：" + msg)
        if ok:                                                 # 证明也漏过一回（见 verify.py 的 lec），所以再用另一条路查一遍：和原来的 RTL 并排跑
            import gate
            ok, msg = gate.check(F.folder(case) / "placed.v", f"{name}_placed", True)
            say(("PASS  " if ok else "FAIL  ") + msg)
        if not ok:
            r["error"] = "摆好以后的网表和原来的不是同一个电路"
    return r


def route(name: str, threads: int = 2, again: bool = False) -> dict:
    case = json.loads((F.OUT / name / "case.json").read_text(encoding="utf-8")) | ({"again": True} if again else {})
    r = F.route(case, threads)
    print(F.line(r), flush=True)
    if "error" in r:
        return r
    r = F.signoff(case)
    print(F.line(r), r["why"], flush=True)
    return r


def check(name: str, quick: bool = False) -> bool:
    import verify
    ok, msg = verify.layout(name, quick)
    print(("PASS  " if ok else "FAIL  ") + msg, flush=True)
    case = json.loads((F.OUT / name / "case.json").read_text(encoding="utf-8"))
    p = "u_cpu.u_core.u_regs.rf." if case.get("top") == "soc_top" else "u_core.u_regs.rf."
    s = H.strobe(name, p)
    for what in next(iter(s.values())):
        at = min(s, key=lambda c: s[c][what])
        print(f"{'PASS' if s[at][what] > 0 else 'FAIL'}  {what}：九个 corner 里最差的是 {at}，还剩 {s[at][what]:+.3f} ns", flush=True)
        ok = ok and s[at][what] > 0
    return ok


def shuffle(key: str = "hand") -> bool:
    """做好的核，寄存器堆以外的单元全部随便扔，再让搜索摆回去：走多少步才够？"""
    import gzip
    import random
    import cellnet as C
    d = json.loads(gzip.decompress((HERE / "data/nets" / f"{key}.at.json.gz").read_bytes()))
    f = HERE / "build" / f"shuffle_{key}.v"
    f.parent.mkdir(exist_ok=True)
    f.write_bytes(gzip.decompress((HERE / "data/nets" / f"{key}.v.gz").read_bytes()))
    c = H.Chip(C.read(f, "rv32_top"), d["rows"], d["sites"])
    c.blocked, c.pins = [tuple(x) for x in d["blocked"]], {k: tuple(v) for k, v in d["pins"].items()}
    c.at, c.fixed = {i: tuple(v[:3]) for i, v in d["at"].items()}, {i for i, v in d["at"].items() if v[3]}
    for i in [i for i in c.m["cells"] if i not in c.at]:
        del c.m["cells"][i]                                    # 井抽头这一类，不归搜索管
    book, r = c.wire(), random.Random(1)
    free = [i for i in c.at if i not in c.fixed]
    print(f"做好的核：{len(c.at):,} 个单元，{len(free):,} 个可以动，线 {book / 1000:.1f} mm")
    for i in free:
        c.at[i] = (r.randrange(c.rows), r.randrange(c.sites - 20), r.randrange(2))
    print(f"打散以后：{c.wire() / 1000:.1f} mm")
    start, last = dict(c.at), 0.0
    for m in (0.1, 1, 10, 40):
        c.at = dict(start)
        t = time.time()
        c.refine(moves=int(m * 1e6), t0=60, window=250, pins=3, cap=7)
        last = c.wire()
        print(f"走 {m:>4} 百万步：{last / 1000:6.1f} mm，是做好的 {last / book:.2f} 倍，{time.time() - t:.0f} 秒", flush=True)
    ok = last < 1.15 * book
    print(("PASS" if ok else "FAIL") + "  从零开始也摆得回来" + ("" if last < book else "，还差一点：做好的那份是从工具的草稿出发的"))
    return ok


def main(a: list[str]) -> int:
    if a[:1] == ["shuffle"]:
        return 0 if shuffle(*a[1:2]) else 1
    if len(a) < 2 or a[0] not in ("make", "route", "antenna", "check"):
        print(__doc__)
        return 0 if not a else 2
    os.nice(5)
    if a[0] == "make":
        o = {k: v if k == "net" else float(v) for k, v in (x.split("=", 1) for x in a[2:] if "=" in x)}
        r = make(a[1], o, "soc" in a[2:])
        if "error" in r or "route" not in a[2:]:
            return int("error" in r)
        return int("error" in route(a[1], int(o.get("threads", 2))))
    if a[0] in ("route", "antenna"):
        r = route(a[1], int(a[2]) if len(a) > 2 else 2, a[0] == "antenna")
        return int("error" in r)
    return 0 if check(a[1], "quick" in a) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
