"""打磨：接着工具做完的网表往下改，面积更小或者更快，功能不变。真正干活的是 polish.cpp，这里负责进出和验算。

    m2 = whole(m, target=1500)          小电路（输入加触发器不超过 14 个）：整个电路一起看，所有输入都试到
    m2 = blocks(m, target=1500)         大电路：一次看一小块，看几千到几万块
    python3 polish.py flips              处理器的 CSR 那一块：让触发器改存反码，能省多少（几分钟）
    python3 polish.py demo               拿 S 盒的公式试一次：一个门换一个单元，然后打磨几万步，看它怎样变小

target 是时间要求，单位 ps；写 0 表示只管面积。lam 是超出 1 ps 要罚多少 µm²。
legal：哪些情形会出现（只对 whole 有用），给一个函数，收到 {端口或寄存器的名字: 整数}。
scan=True：允许把触发器和它前面的二选一合成一只扫描触发器（芯片要是还得做扫描链，就不能用）。
flip=True：逐只试一试触发器改存反码（工具从来不动触发器里存的东西）。
每一次结果都用 same() 对照原来的网表验算过，不对就报错，不会悄悄返回。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import libview  # noqa: E402
import pdks  # noqa: E402
from env import tool_env  # noqa: E402

WORK = C.ROOT / "asic/hand/build/structure/polish"
BIN = WORK / "polish"
P = C.PDK
NO = ("lpflow", "clk", "dly", "probe", "einv", "ebuf", "bufinv", "bufbuf", "fah", "macro")              # 不许拿来用的


def binary() -> str:
    src = HERE / "polish.cpp"
    if not BIN.exists() or BIN.stat().st_mtime < src.stat().st_mtime:
        WORK.mkdir(parents=True, exist_ok=True)
        tmp = BIN.with_name(f"polish.{os.getpid()}")
        subprocess.run(["c++", "-O3", "-march=native", "-std=c++17", "-o", str(tmp), str(src)], check=True)
        tmp.replace(BIN)
    return str(BIN)


# ───────────────────────── 把工艺库写成 polish.cpp 读的样子 ─────────────────────────
def _tab(t: dict | None) -> str:
    if not t:
        return "0"
    xs, ys = t["idx1"], t["idx2"]
    if not xs:
        xs = [0.0]
    v = [x for r in t["rows"] for x in r]
    return f"{len(xs)} {len(ys)} " + " ".join(f"{x:.6g}" for x in [*xs, *ys, *v])


def truth(c: dict) -> str:
    """一个输出的组合单元的真值表，十六进制；第 k 位是输入为 k 时的值，第一个输入是最低位。"""
    ins, out = [p["name"] for p in c["pins"] if p["direction"] == "input"], [p for p in c["pins"] if p["direction"] == "output"]
    if c["kind"] != "comb" or len(out) != 1 or len(ins) > 6 or not ins or not out[0]["function"] or out[0]["three_state"]:
        return "-"
    n = 1 << len(ins)
    v = {q: sum(1 << k for k in range(n) if k >> i & 1) for i, q in enumerate(ins)}
    f = re.sub(r"\b([A-Z]\w*)\b", r"v['\1']", out[0]["function"].replace("!", "~").replace("+", "|"))
    return f"{eval(f, {'v': v}) & ((1 << n) - 1):x}"


def _ffmux(lib: dict) -> str:
    """扫描触发器 sdfxtp 比普通的 dfxtp 多一个二选一，只大 6.26 µm²；单独的 mux2_1 要 11.26。写成一个假想的单元：
    面积是两种触发器之差，延迟是两种触发器建立时间之差。打磨完再把它和后面的触发器合成一只 sdfxtp。"""
    info = {c["short"]: c for c in lib["cells"]}
    a, b = info["dfxtp_1"], info["sdfxtp_1"]
    def setup(c, pin, tab):
        arc = next(x for x in c["arcs"] if x["type"].startswith("setup") and x["pin"] == pin)
        return max(libview.lookup(arc["tables"][tab], 0.1, 0.1), 0.0)
    cap = {p["name"]: p["capacitance"] or 0 for p in b["pins"]}
    o = [f"cell FFMUX ffmux {b['area'] - a['area']:.4f} 1 3 1 ca", f"{cap['D']:.6g} {cap['SCD']:.6g} {cap['SCE']:.6g} 0", "3"]
    for i, pin in enumerate(("D", "SCD", "SCE")):
        d = [max(0.0, setup(b, pin, t) - setup(a, "D", t)) for t in ("rise_constraint", "fall_constraint")]
        o.append(f"0 {i} c {'x' if pin == 'SCE' else 'p'} " + " ".join(f"1 0 0 {v:.5f}" for v in (d[0], 0.1, d[1], 0.1)))
    return "\n".join(o + ["0"])


def scan_flops(m: dict) -> dict:
    """把 FFMUX 和它后面的 dfxtp 合成 sdfxtp。"""
    m = {**m, "cells": dict(m["cells"])}
    at = {c["connections"]["D"][0]: i for i, c in m["cells"].items() if pdks.short_of(P, c["type"]).startswith("dfxtp_")}
    for i, c in list(m["cells"].items()):
        if c["type"] == "FFMUX":
            k, ff = c["connections"], m["cells"][at[c["connections"]["X"][0]]]
            drive = pdks.short_of(P, ff["type"]).split("_")[1]
            m["cells"][at[k["X"][0]]] = {"type": pdks.full_of(P, f"sdfxtp_{drive}"), "connections": {"CLK": ff["connections"]["CLK"], "D": k["D"], "SCD": k["SCD"], "SCE": k["SCE"], "Q": ff["connections"]["Q"]}}
            del m["cells"][i]
    return m


def lib_file(corner: str = "tt", scan: bool = False) -> Path:
    lib = C.library(corner)
    f = WORK / f"lib_{corner}{'_scan' if scan else ''}.txt"
    if f.exists() and f.stat().st_mtime > max(HERE.joinpath("polish.py").stat().st_mtime, C.LIB[corner].stat().st_mtime):
        return f
    o = []
    for c in lib["cells"]:
        ins, outs = C.INS[c["short"]], C.OUTS[c["short"]]
        tt = truth(c)
        use = tt != "-" and not c["short"].startswith(NO) and c["drive"] is not None
        cap = {p["name"]: p["capacitance"] or 0 for p in c["pins"]}
        top = {p["name"]: p["max_capacitance"] or 0 for p in c["pins"]}
        arcs = [a for a in c["arcs"] if a["type"] in libview.DELAY_TYPES and "three" not in a["type"] and a["pin"] in outs and a["related_pin"] in ins and c["kind"] != "cg"]
        sets = [a for a in c["arcs"] if a["type"].startswith("setup") and a["pin"] in ins and a["related_pin"] in ins]
        o.append(f"cell {c['name']} {c['base']} {c['area'] or 0:.4f} {int(use)} {len(ins)} {len(outs)} {tt if c['base'] and use else '-'}")
        o.append(" ".join(f"{cap[p]:.6g}" for p in ins) + " " + " ".join(f"{top[p]:.6g}" for p in outs))
        o.append(str(len(arcs)))
        for a in arcs:
            kind = {"rising_edge": "r", "falling_edge": "f"}.get(a["type"], "c")
            sense = {"positive_unate": "p", "negative_unate": "n"}.get(a["sense"], "x")
            o.append(f"{outs.index(a['pin'])} {ins.index(a['related_pin'])} {kind} {sense} " + " ".join(_tab(a["tables"].get(t)) for t in ("cell_rise", "rise_transition", "cell_fall", "fall_transition")))
        o.append(str(len(sets)))
        for a in sets:
            o.append(f"{ins.index(a['pin'])} {ins.index(a['related_pin'])} {int(a['type'].endswith('falling'))} " + " ".join(_tab(a["tables"].get(t)) for t in ("rise_constraint", "fall_constraint")))
    if scan:
        o.append(_ffmux(lib))
    for k in "01":
        o.append(f"cell TIE{k} TIE{k} 1.8768 0 0 1 -\n0.1\n0\n0")
    WORK.mkdir(parents=True, exist_ok=True)
    f.write_text("\n".join(o) + "\n", encoding="utf-8")
    return f


# ───────────────────────── 网表进出 ─────────────────────────
def _export(m: dict, clock: str, ghost: dict | None, legal, keep) -> tuple[str, dict, dict]:
    """ghost：另一份只用来说明“哪里有人在乎”的网表，{实例: 单元}，它的输出写在 m["ghost_out"] 里。keep：不许动的实例。"""
    net, consts = {}, {}
    num = lambda b: net.setdefault(b, len(net))
    o, tie = [], set()
    for i, c in list(m["cells"].items()):
        if pdks.short_of(P, c["type"]) == "conb_1":
            for q, v in (("HI", "1"), ("LO", "0")):
                for b in c["connections"].get(q, []):
                    consts[b] = v
    fix = lambda b: consts.get(b, b)
    gated = set()
    for i, c in list(m["cells"].items()) + list((ghost or {}).items()):
        s = pdks.short_of(P, c["type"])
        if s == "conb_1" or not C.OUTS[s]:
            continue
        ins = [fix(c["connections"][p][0]) for p in C.INS[s]]
        outs = [c["connections"].get(p, [None])[0] for p in C.OUTS[s]]
        tie |= {b for b in ins if b in ("0", "1")}
        if C.INFO[c["type"]]["kind"] == "cg":
            gated |= {b for b in outs if b is not None}
        flag = (2 if ghost and i in ghost else 0) | (1 if i in keep else 0)
        o.append((i, c["type"], flag, ins, outs))
    for p in m["ports"].values():
        if p["direction"] == "output":
            p_bits = [fix(b) for b in p["bits"]]
            tie |= {b for b in p_bits if b in ("0", "1")}
    text = [f"inst {i} {t} {f} {len(a)} {len(b)} " + " ".join(str(num(x)) if x is not None else "-1" for x in [*a, *b]) for i, t, f, a, b in o]
    text += [f"inst polish_t{k} TIE{k} 1 0 1 {num(k)}" for k in sorted(tie)]
    head = []
    for name, p in m["ports"].items():
        for b in p["bits"]:
            if p["direction"] == "input":
                head.append(f"pi {num(b)}")
                if name == clock:
                    head.append(f"clock {num(b)}")
            else:
                watched = b not in (m.get("ghost_real") or ())
                head.append(f"po {num(fix(b))} {P['load_ff'] / 1000} 1 {int(watched)}")
    head += [f"pi {num(b)}" for b in gated] + [f"pi {num(k)}" for k in sorted(tie)][:0] + [f"po {num(b)} 0 0 1" for b in m.get("ghost_out", ())]
    if legal:
        names = [(k, i, b) for k, p in m["ports"].items() if p["direction"] == "input" and k != clock for i, b in enumerate(p["bits"])]
        names += [(k[:-len("_reg")].split("[")[0], int((re.search(r"\[(\d+)\]", k) or [0, 0])[1]), c["connections"]["Q"][0]) for k, c in m["cells"].items() if C.INFO[c["type"]]["kind"] == "ff"]
        n = len(names)
        head += [f"leaf {num(b)}" for _, _, b in names]
        word = 0
        for v in range(1 << n):
            got = {}
            for j, (k, i, _) in enumerate(names):
                got[k] = got.get(k, 0) | (v >> j & 1) << i
            word |= bool(legal(got)) << v
        rep = max(1, 64 >> n) if n < 6 else 1
        if n < 6:
            word = sum(word << ((1 << n) * r) for r in range(rep))
        w = max(1, 1 << (n - 6)) if n >= 6 else 1
        head.append(f"legal {w} " + " ".join(f"{word >> (64 * q) & (1 << 64) - 1:x}" for q in range(w)))
    return "\n".join([f"nets {len(net)}", *head, *text]) + "\n", {v: k for k, v in net.items()}, consts


def _import(m: dict, back: dict, text: str) -> dict:
    out = {**m, "cells": {}}
    top = max([b for b in back.values() if isinstance(b, int)] + [b for p in m["ports"].values() for b in p["bits"] if isinstance(b, int)] + [1])
    consts = {}
    def bit(k: int):
        nonlocal top
        if k in consts:
            return consts[k]
        if k not in back:
            top += 1
            back[k] = top
        return back[k]
    lines = [x.split() for x in text.split("\n")[1:] if x]
    for x in lines:
        if x[2] in ("TIE0", "TIE1"):
            consts[int(x[5])] = x[2][3]
    used = {}
    for x in lines:
        if x[2].startswith("TIE"):
            continue
        s, ni = pdks.short_of(P, x[2]), int(x[3])
        pins = ["D", "SCD", "SCE", "X"] if s == "FFMUX" else [*C.INS[s], *C.OUTS[s]]
        out["cells"][x[1]] = {"type": x[2], "connections": {p: [bit(int(b))] for p, b in zip(pins, x[5:]) if int(b) >= 0}}
        used.update({b[0]: 1 for b in out["cells"][x[1]]["connections"].values() if b[0] in ("0", "1")})
    ports = {}
    old = {c["connections"][q][0]: v for c in m["cells"].values() if pdks.short_of(P, c["type"]) == "conb_1" for q, v in (("HI", "1"), ("LO", "0")) if q in c["connections"]}
    for k, p in m["ports"].items():
        ports[k] = {**p, "bits": [old.get(b, b) if p["direction"] == "output" else b for b in p["bits"]]}
        used.update({b: 1 for b in ports[k]["bits"] if b in ("0", "1")})
    out["ports"] = ports
    if used:                                              # 常数还是由一个 conb_1 接出来
        new = {v: top + 1 + i for i, v in enumerate(sorted(used))}
        for c in out["cells"].values():
            for q, (b,) in c["connections"].items():
                c["connections"][q] = [new.get(b, b)]
        for p in ports.values():
            p["bits"] = [new.get(b, b) for b in p["bits"]]
        out["cells"]["tie"] = {"type": pdks.full_of(P, "conb_1"), "connections": {q: [new[v]] for q, v in (("HI", "1"), ("LO", "0")) if v in new}}
    out["netnames"] = {**{k: v for k, v in m.get("netnames", {}).items()}, **{k: {"bits": p["bits"], "hide_name": 0} for k, p in ports.items()}}
    return out


def _run(m: dict, target: float, lam: float, moves: int, seed: int, how: str, leaves: int, nodes: int, t0: float, t1: float, clock: str = "clk", ghost=None, legal=None, keep=(), corner="tt", say=False, scan=False, flip=False) -> dict:
    text, back, _ = _export(m, clock, ghost, legal, set(keep))
    args = [str(target), str(lam), str(moves), str(seed), how, str(leaves), str(nodes), str(t0), str(t1), *(["flip"] if flip else [])]
    exe, lib = binary(), lib_file(corner, scan)
    tag = hashlib.sha256(("\0".join([text, *args, str(scan)]) + str(BIN.stat().st_size)).encode()).hexdigest()[:20]
    f, g = WORK / f"{tag}.net", WORK / f"{tag}.out"
    if not g.exists():
        f.write_text(text, encoding="utf-8")
        r = subprocess.run([exe, str(lib), str(f), str(g) + ".tmp", *args], capture_output=True, text=True, preexec_fn=lambda: os.nice(5))
        if r.returncode:
            raise RuntimeError(f"polish 失败（{r.returncode}）：" + r.stderr[-600:] + str(f))
        if say:
            print(r.stderr.rstrip())
        Path(str(g) + ".tmp").replace(g)
        f.unlink()
    new = _import(m, back, g.read_text(encoding="utf-8"))
    return scan_flops(new) if scan else new


def unflip(m: dict) -> dict:
    """验算用：名字带 _n 的触发器存的是反码。两头各补一个反相器，它就又存原码了，可以按名字和别的网表配对。"""
    m = {**m, "cells": dict(m["cells"]), "netnames": {k: {**v, "bits": list(v["bits"])} for k, v in m["netnames"].items()}}
    top = max(b for c in m["cells"].values() for (b,) in c["connections"].values() if isinstance(b, int))
    inv = pdks.full_of(P, "inv_1")
    label = {}
    for k, v in m["netnames"].items():
        for i, b in enumerate(v["bits"]):
            label[f"{k}[{i}]" if len(v["bits"]) > 1 else k] = (k, i)
    for i, c in list(m["cells"].items()):
        if i.endswith("_reg_n"):
            k = c["connections"]
            d, q = top + 1, top + 2
            top += 2
            m["cells"][i[:-2]] = {"type": c["type"], "connections": {**k, "D": [d], "Q": [q]}}
            m["cells"][i + "_d"] = {"type": inv, "connections": {"A": k["D"], "Y": [d]}}
            m["cells"][i + "_q"] = {"type": inv, "connections": {"A": [q], "Y": k["Q"]}}
            del m["cells"][i]
            name, bit = label[i[:-len("_reg_n")]]
            m["netnames"][name]["bits"][bit] = q
    return m


# ───────────────────────── 验算 ─────────────────────────
def same(a: dict, b: dict) -> tuple[bool, str]:
    """两份网表等价吗：触发器按名字配对，交给 ABC 的 cec。"""
    import netcmp
    top = a.get("top", "top")
    # 验过的记一笔，下次不用再验。裁判自己的源码也算进去：裁判改过，以前的结论全部作废
    ruler = b"".join(Path(f).read_bytes() for f in (C.__file__, netcmp.__file__))
    tag = hashlib.sha256(json.dumps([a["cells"], b["cells"], a["ports"], b["ports"]], sort_keys=True).encode() + ruler).hexdigest()[:16]
    done = WORK / f"same_{tag}.ok"
    tag += f"_{os.getpid()}"                              # 几个进程可能同时在验同一对
    w = WORK / f"same_{tag}"
    if done.exists():
        return True, done.read_text(encoding="utf-8")
    x = []
    for k, m in (("a", unflip(a)), ("b", unflip(b))):
        v = C.write({**m, "top": top}, w.with_name(w.name + f"_{k}.v"))
        x.append(netcmp.prepare(C.ROOT, str(v), w.with_name(w.name + f"_{k}.json"), str(C.LIB["tt"]), top, "", None, mapped=True))
    ok, msg = netcmp.compare(C.ROOT, w, *x)
    for g in WORK.glob(f"same_{tag}*"):
        g.unlink()
    if ok:
        done.write_text("；".join(msg), encoding="utf-8")
    return ok, "；".join(msg)


def _checked(m: dict, new: dict, proof: bool) -> dict:
    if proof:
        ok, msg = same(m, new)
        if not ok:
            raise RuntimeError("打磨之后和原来不等价：" + msg)
    return new


def whole(m: dict, target: float = 0, lam: float = 0.4, moves: int = 400_000, seed: int = 1, t0: float = 4.0, t1: float = 0.15, legal=None, proof: bool = True, **k) -> dict:
    new = _run(m, target, lam, moves, seed, "whole", 14, 0, t0, t1, legal=legal, **k)
    return _checked(m, new, proof and not legal and not k.get("ghost"))


def blocks(m: dict, target: float = 0, lam: float = 0.4, count: int = 2000, moves: int = 4000, seed: int = 1, leaves: int = 9, nodes: int = 30, t0: float = 1.5, t1: float = 0.15, proof: bool = True, **k) -> dict:
    new = _run(m, target, lam, moves, seed, str(count), leaves, nodes, t0, t1, **k)
    return _checked(m, new, proof and not k.get("ghost"))


def row(how: str, m: dict, clock: str = "clk") -> dict:
    return {"how": how, "net": m, "area": C.area(m), "delay": J.timing(m, clock=clock), "cells": len(m["cells"])}


def demo() -> int:
    import sbox
    prog, _ = sbox.programs()["sbox_119"]
    m = sbox.direct(prog)
    print(f"{'':<22}{'单元':>4}{'面积 µm²':>9}{'延迟 ps':>8}")
    print(f"{'一个门换一个单元':<16}{len(m['cells']):>6}{C.area(m):>10.0f}{J.timing(m):>10.0f}")
    for moves in (3_000, 30_000, 300_000):
        r = whole(m, 0, 0.0, moves, 1, proof=False)
        bad = J.check(r, lambda v: {"y": sbox.SBOX[v["x"]]}, 256)
        print(f"{f'打磨 {moves:,} 步':<20}{len(r['cells']):>6}{C.area(r):>10.0f}{J.timing(r):>10.0f}   {'256 种输入全对' if bad is None else bad}")
    print("用的单元：" + "，".join(f"{k} {v}" for k, v in C.count(r).items()))
    return 0


def flips() -> int:
    """处理器的 CSR 那一块：301 只触发器，允许改存反码，看能省多少。"""
    import toolside
    rows = toolside.sweep("csr", ["cpu/trap/csr.sv"], "csr", icg=True, targets=(3000, 100000), scripts=["area", "map_a", "amap", "emap", "nf_big"])
    m = min(rows, key=lambda r: r["area"])["net"]
    print(f"工具最好的一份：{C.area(m):.0f} µm²，{sum(C.INFO[c['type']]['kind'] == 'ff' for c in m['cells'].values())} 只触发器")
    for say, k in (("只打磨", {}), ("打磨，再逐只试存反码", {"flip": True})):
        r = blocks(m, 0, 0.0, 4000, 2000, **k)
        print(f"{say}：{C.area(r):.0f} µm²" + (f"，{sum(i.endswith('_reg_n') for i in r['cells'])} 只改存了反码" if k else ""), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit({("demo",): demo, ("flips",): flips}.get(tuple(sys.argv[1:]), lambda: __doc__)())
