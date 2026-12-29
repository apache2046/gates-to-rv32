"""工具这一边的最好成绩：同一份 RTL，把有经验的人会试的脚本都试一遍。

    rows = sweep("sbox", ["asic/hand/structure/rtl/sbox_table.sv"], "sbox")      每一行：怎么做的、网表、面积、延迟
    print(J.table(J.front(rows)))                                                没有被别人同时比下去的那几个

一次综合分两段，这里拆开来换：
  前端（Yosys）    把 RTL 变成与门、异或、二选一：有的先让 ABC 整理一遍，有的不整理，加法器有几种
  后端（ABC）      用库里的单元去盖。SCRIPTS 里有三类：课程自己的三份和 LibreLane 发布的九份“策略”；ABC 新旧两套命令的十三种组合；
                   名字以 asis 开头的十九份，不重新组织逻辑，照式子写的样子只挑单元。前两类都会先把逻辑拆开重组，
                   你在 RTL 里想好的结构可能就在那一步丢了；第三类正好相反，结构写得好时，最小的往往是它们
目标延迟（ps）对大多数脚本有影响，所以每份脚本再配几个目标。最后一个 100000 等于说“多慢都行”：不能干脆不给目标，那样 ABC 反而挑得差（见“标准单元库”一章）。
"""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import asic  # noqa: E402
import libview  # noqa: E402
import pdks  # noqa: E402
from env import tool_env  # noqa: E402

ROOT, OUT = C.ROOT, C.ROOT / "asic/hand/build/structure"
_b, _rw, _rwz, _rf, _rfz = "balance", "drw -l", "drw -l -z", "drf -l", "drf -l -z"
RESYN2 = [_b, _rw, _rf, _b, _rw, _rwz, _b, _rfz, _rwz, _b]
RS = [_b, "resub -K 6", _rw, "resub -K 6 -N 2", _rf, "resub -K 8", _b, "resub -K 8 -N 2", _rw, "resub -K 10", _rwz, "resub -K 10 -N 2", _b, "resub -K 12", _rfz, "resub -K 12 -N 2", _rwz, _b]     # ABC 手册里的 compress2rs
CHOICE = ["fraig_store", *RESYN2, "fraig_store", *RESYN2, "fraig_store", "fraig_restore"]
CHOICE2 = ["fraig_store", _b, "fraig_store", *RESYN2, "fraig_store", *RESYN2, "fraig_store", *RESYN2, "fraig_store", "fraig_restore"]
TUNE = ["buffer -c", "topo", "upsize {D}", "dnsize {D}"]                # map -a 和 emap 后面要先 topo 再接它：次序不对，buffer 有时会报错，整份结果就没有了
MFS = ["topo", "mfsmap -a -e -z -R 20", "topo"]                       # ABC 自己的“盖完以后再改”


def _librelane(area: bool, first: list, second: list, map2: list) -> list:
    """LibreLane 的 AREA 0 – 2、4 和 DELAY 0 – 3：同一个骨架，换里面的几段。"""
    amap, old = "amap -m -Q 0.1 -F 20 -A 20 -C 5000", "map -B 0.2 -A 0.9 -M 0"
    return ["fx", "mfs", "strash", _rf, *first, "scleanup", *second, amap if area else old, *map2, "&get -n", "&st", "&dch", "&nf", "&put", *TUNE]


SCRIPTS: dict[str, list[str]] = {
    "area": asic.abc_script("area", 0).replace("-D 0", "{D}").split("\n"),
    "speed": asic.abc_script("speed", 0).replace("-D 0", "{D}").split("\n"),
    "keep": J.keep_structure("keep", 0).replace("-D 0", "{D}").split("\n"),
    "AREA0": _librelane(True, RESYN2, CHOICE2, []),
    "AREA1": _librelane(True, RESYN2, CHOICE2, ["strash", *CHOICE2, "amap -m -Q 0.1 -F 20 -A 20 -C 5000"]),
    "AREA2": _librelane(True, CHOICE2, CHOICE2, ["strash", *CHOICE2, "amap -m -Q 0.1 -F 20 -A 20 -C 5000"]),
    "AREA3": ["strash", "dch", "map -B 0.9", "topo", *TUNE],
    "AREA4": _librelane(True, RESYN2, CHOICE, []),
    "DELAY0": _librelane(False, RESYN2, [], []),
    "DELAY1": _librelane(False, RESYN2, CHOICE2, ["strash", *CHOICE2, "map"]),
    "DELAY2": _librelane(False, RESYN2, CHOICE, ["strash", *CHOICE, "map"]),
    "DELAY4": ["&get -n", "&st", "&dch", "&nf", *(["&st", "&syn2", "&if -g -K 6", "&synch2", "&nf"] * 5), "&put", *TUNE],
    "amap": ["strash", *CHOICE2, "amap -m -Q 0.1 -F 20 -A 20 -C 5000", *TUNE],
    "amap_dch": ["strash", "dch", "amap -m -Q 0.1 -F 20 -A 20 -C 5000", *TUNE],
    "dch_map_a": ["strash", "dch", "map -a", "topo", *TUNE],
    "map_a": ["strash", "ifraig", "scorr", "dc2", "dc2", "dch -f", "map -a", "topo", *TUNE],
    "map_a_mfs": ["strash", "ifraig", "scorr", "dc2", "dc2", "dch -f", "map -a", *MFS, *TUNE],
    "nf_big": ["&get -n", "&fraig -x", "&syn4", "&dch -f", "&nf -R 1000 -F 20 -A 20 -a 10", "&put", *TUNE],
    "nf_mfs": ["&get -n", "&fraig -x", "&syn3", "&syn4", "&dch -f", "&nf -R 100 -a 10", "&put", *MFS, *TUNE],
    "emap": ["strash", "ifraig", "scorr", "dc2", "dc2", "dch -f", "emap -a", *MFS, *TUNE],
    "syn3": ["&get -n", "&syn3", "&syn3", "&dch -f", "&nf {D}", "&put", *TUNE],
    "resyn_rs": ["strash", *RS, *RS, *RS, "dch", "map -B 0.9 {D}", "topo", *TUNE],
    "resyn_rs_amap": ["strash", *RS, *RS, *RS, "dch", "amap -m -Q 0.1 -F 20 -A 20 -C 5000", *TUNE],
    "lut_area": ["strash", "dch", "if -a -K 6", "mfs2 -a", "strash", "dch", "if -a -K 6", "mfs2 -a", "strash", "dch", "amap -m -Q 0.1 -F 20 -A 20 -C 5000", *TUNE],
    "lut_speed": ["strash", "if -g -K 6 -C 8", "strash", "if -g -K 6 -C 8", "strash", "dch", "map -B 0.9 {D}", "topo", *TUNE],
}
AMAP, AMAP200 = "amap -m -Q 0.1 -F 20 -A 20 -C 5000", "amap -m -F 200 -A 200 -C 5000"
_noxor = lambda x: x.replace(" -m", " -m -x")          # 不认异或：异或由更小的门拼，中间结果就有机会合用
_again = lambda n: ["strash", *[AMAP200, "topo", "strash", "dch"] * (n - 1), AMAP200]          # 挑完了拆开再挑，一共 n 遍
SCRIPTS |= {f"asis_{k}": [*v, *TUNE] for k, v in {
    "amap": ["strash", AMAP], "amap_x": ["strash", _noxor(AMAP)], "amap200": ["strash", AMAP200], "amap200_x": ["strash", _noxor(AMAP200)],
    "dch200": ["strash", "dch", AMAP200], "dch200_x": ["strash", "dch", _noxor(AMAP200)], "twice": _again(2), "five": _again(5), "amap_mfs": ["strash", AMAP, *MFS],
    "map": ["strash", "map -B 0.9 {D}", "topo"], "dch_map": ["strash", "dch", "map -B 0.9 {D}", "topo"], "map_a": ["strash", "map -a", "topo"],
    "nf_fast": ["&get -n", "&st", "&nf", "&put"], "nf": ["&get -n", "&st", "&nf -p -R 1000", "&put"], "dch_nf": ["&get -n", "&st", "&dch", "&nf -p -R 1000", "&put"],
    # emap 会自己用两个输出的单元（全加器、半加器）
    "emap": ["strash", "emap -a", "topo"], "dch_emap": ["strash", "dch", "emap -a", "topo"], "dc2_emap": ["strash", "ifraig", "scorr", "dc2", "dc2", "strash", "emap -a", "topo"],
    "emap_mfs": ["strash", "emap -a", *MFS]}.items()}
TARGETLESS = {"AREA3"}                                # 不看目标的，只跑一次就够：其余的 upsize / dnsize 都看
FRONTS = {"": "synth -top {top} -flatten", "noabc": "synth -top {top} -flatten -noabc"}
DONT = list(C.PDK["dont_use"]) + sorted({pdks.full_of(C.PDK, c["short"]) for c in C.library()["cells"] if c["kind"] == "ff" and libview.seq_row(c)["enable"]})
TIE = pdks.full_of(C.PDK, "conb_1")
# Yosys 的通用门，写成 BLIF 里的真值表（输入的次序在前面）
GENERIC = {"$_NOT_": ("A", ["0"]), "$_BUF_": ("A", ["1"]), "$_AND_": ("AB", ["11"]), "$_NAND_": ("AB", ["0-", "-0"]), "$_OR_": ("AB", ["1-", "-1"]), "$_NOR_": ("AB", ["00"]), "$_XOR_": ("AB", ["10", "01"]),
           "$_XNOR_": ("AB", ["11", "00"]), "$_ANDNOT_": ("AB", ["10"]), "$_ORNOT_": ("AB", ["1-", "-0"]), "$_MUX_": ("ABS", ["1-0", "-11"]), "$_NMUX_": ("ABS", ["0-0", "-01"]),
           "$_AOI3_": ("ABC", ["0-0", "-00"]), "$_OAI3_": ("ABC", ["00-", "--0"]), "$_AOI4_": ("ABCD", ["0-0-", "0--0", "-00-", "-0-0"]), "$_OAI4_": ("ABCD", ["00--", "--00"])}


def digest(*parts) -> str:
    return hashlib.sha256("\0".join(map(str, parts)).encode()).hexdigest()[:16]


def yosys(script: str, folder: Path, tag: str) -> str:
    (folder / f"{tag}.ys").write_text(script, encoding="utf-8")
    r = subprocess.run(["yosys", "-q", "-s", f"{tag}.ys"], cwd=folder, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    if r.returncode:
        raise RuntimeError(f"{tag}：" + (r.stdout + r.stderr)[-600:])
    return r.stdout + r.stderr


def front_end(folder: Path, sources: list[str], top: str, how: str, defs: str = "", params: dict | None = None, icg: bool = False) -> str:
    """RTL → 展开以后、还没有挑单元的样子：触发器已经换成库里的，组合逻辑还是通用的门。再把组合逻辑单独写成一份 BLIF，
    触发器的输出当成它的输入，触发器的输入当成它的输出（Yosys 自己的 abc 命令也是这样剪的）。返回文件名（不带后缀）。"""
    text = "".join((ROOT / s).read_text(encoding="utf-8") for s in sources)
    cmd, _, adder = how.partition("+")
    line = FRONTS[cmd].format(top=top) + (f" -extra-map +/choices/{asic.ADDERS[adder]}.v" if adder else "")
    par = "chparam " + " ".join(f"-set {k} {v}" for k, v in (params or {}).items()) + f" {top}\n" if params else ""
    tag = f"fe_{digest(text, line, defs, par, icg)}"
    if not (folder / f"{tag}.blif").exists():
        p, gate = C.PDK, ""
        if icg:
            gate = f"clockgate -pos {pdks.full_of(p, p['icg'])} {p['icg_pins']}" + "".join(f" -tie_lo {x}" for x in p["icg_tie"]) + " -min_net_size 4\n"
        src = " ".join(str(ROOT / s) for s in sources)
        dont = " ".join(f"-dont_use {x}" for x in DONT)
        yosys(f"read_liberty -lib -ignore_miss_func {C.LIB['tt']}\nread_verilog -sv {defs} {src}\n{par}{line}\n{gate}dfflibmap -liberty {C.LIB['tt']} {dont}\nopt_merge\nsetundef -zero\nopt_clean -purge\nwrite_json {tag}.tmp\n", folder, tag)
        mods = json.loads((folder / f"{tag}.tmp").read_text(encoding="utf-8"))["modules"]
        m = next(x for x in mods.values() if int(str(x["attributes"].get("top", "0")), 2))
        body, drive, need = [], set(), []
        w = lambda b: {"0": "zero", "1": "one", "x": "zero"}.get(b, f"n{b}")
        keep = {}
        for n, c in m["cells"].items():
            k = {q: b[0] for q, b in c["connections"].items() if b}
            if c["type"] in GENERIC or c["type"] in C.INFO and C.INFO[c["type"]]["kind"] == "comb":      # dfflibmap 会带来库里的反相器，也当成逻辑
                if c["type"] in GENERIC:
                    pins, rows = GENERIC[c["type"]]
                    out = "Y"
                else:
                    info = C.INFO[c["type"]]
                    if info["base"] != "inv":
                        raise RuntimeError(f"没有想到会有 {c['type']}")
                    pins, rows, out = "A", ["0"], "Y"
                body.append(f".names {' '.join(w(k[q]) for q in pins)} {w(k[out])}\n" + "\n".join(r + " 1" for r in rows))
            elif c["type"].startswith("$"):
                raise RuntimeError(f"还有没展开的 {c['type']}（{n}）")
            else:
                s = pdks.short_of(C.PDK, c["type"])
                keep[n.replace("\\", "")] = {"type": c["type"], "connections": {q: [b] for q, b in k.items()}}
                drive |= {k[q] for q in C.OUTS[s] if q in k}
                need += [k[q] for q in C.INS[s] if q in k]
        ins = [b for x in m["ports"].values() if x["direction"] == "input" for b in x["bits"]] + sorted(drive)
        need += [b for x in m["ports"].values() if x["direction"] == "output" for b in x["bits"]]
        outs = [b for b in dict.fromkeys(need) if isinstance(b, int) and b not in set(ins)]
        text = [".model t", ".inputs " + " ".join(f"n{b}" for b in ins), ".outputs " + " ".join(f"o{b}" for b in outs), ".names one", "1", ".names zero", *body, *(f".names n{b} o{b}\n1 1" for b in outs), ".end"]
        (folder / f"{tag}.json").write_text(json.dumps({"ports": m["ports"], "netnames": {k: v for k, v in m["netnames"].items() if not v.get("hide_name")}, "cells": keep}), encoding="utf-8")
        (folder / f"{tag}.tmp").unlink()
        (folder / f"{tag}.blif").write_text("\n".join(text) + "\n", encoding="utf-8")
    return tag


def assemble(shell: dict, blif: str, top: str) -> dict:
    """ABC 挑好的单元，加上原来的触发器和端口，合成一份完整的网表。"""
    new, alias, cells = {}, {}, {}
    count = max([b for x in shell["ports"].values() for b in x["bits"] if isinstance(b, int)] + [b for c in shell["cells"].values() for (b,) in c["connections"].values() if isinstance(b, int)] + [1])

    def net(name: str):
        nonlocal count
        if name[0] == "n" and name[1:].isdigit() and not name.startswith("new"):
            return int(name[1:])
        if name not in new:
            count += 1
            new[name] = count
        return new[name]

    text = blif.replace("\\\n", " ").split("\n")
    for i, line in enumerate(text):
        x = line.split()
        if not x:
            continue
        if x[0] == ".gate":
            pins = dict(q.split("=", 1) for q in x[2:])
            if x[1] in ("_const0_", "_const1_"):
                alias[net(next(iter(pins.values())))] = x[1][6]
                continue
            cells[f"u{len(cells)}"] = {"type": x[1], "connections": {q: [net(b)] for q, b in pins.items()}}
        elif x[0] == ".names":
            row = text[i + 1].split() if i + 1 < len(text) else []
            if len(x) == 2:
                alias[net(x[1])] = "1" if row == ["1"] else "0"
            elif len(x) == 3 and row == ["1", "1"]:
                alias[net(x[2])] = net(x[1])
            else:
                raise RuntimeError("看不懂的一行：" + line)
    for b in shell["need"]:
        alias.setdefault(b, new.get(f"o{b}", b))
    drive = {b for c in cells.values() for q, (b,) in c["connections"].items() if q in C.OUTS[pdks.short_of(C.PDK, c["type"])]}

    def real(b):
        seen = set()
        while b in alias and b not in seen and b not in drive:
            seen.add(b)
            b = alias[b]
        return b

    outs = {b: real(new[f"o{b}"]) if f"o{b}" in new else b for b in shell["need"]}
    fix = lambda b: outs.get(b, b)
    for n, c in shell["cells"].items():
        s = pdks.short_of(C.PDK, c["type"])
        cells[n] = {"type": c["type"], "connections": {q: [fix(b) if q in C.INS[s] else b] for q, (b,) in c["connections"].items()}}
    for c in cells.values():
        for q, (b,) in c["connections"].items():
            c["connections"][q] = [real(b)]
    ports = {k: {**p, "bits": [real(fix(b)) if p["direction"] == "output" else b for b in p["bits"]]} for k, p in shell["ports"].items()}
    used = sorted({b for c in cells.values() for (b,) in c["connections"].values() if b in ("0", "1")} | {b for p in ports.values() for b in p["bits"] if b in ("0", "1")})
    if used:
        at = {v: count + 1 + i for i, v in enumerate(used)}
        for c in cells.values():
            for q, (b,) in c["connections"].items():
                c["connections"][q] = [at.get(b, b)]
        for p in ports.values():
            p["bits"] = [at.get(b, b) for b in p["bits"]]
        cells["tie"] = {"type": TIE, "connections": {q: [at[v]] for q, v in (("HI", "1"), ("LO", "0")) if v in at}}
    names = {k: {**v, "bits": [real(fix(b)) for b in v["bits"]]} for k, v in shell["netnames"].items()}
    names.update({k: {"hide_name": 0, "bits": list(p["bits"])} for k, p in ports.items()})
    label = {}
    for k, v in sorted(names.items(), key=lambda x: (len(x[0]), x[0])):
        for i, b in enumerate(v["bits"]):
            label.setdefault(b, f"{k}[{i}]" if len(v["bits"]) > 1 else k)
    gates = [c["connections"] for c in cells.values() if C.INFO[c["type"]]["kind"] == "cg"]
    names.update({f"gclk{i}": {"hide_name": 0, "bits": list(k["GCLK"])} for i, k in enumerate(gates)})       # 门控后的时钟也要有名字，比较两份网表时才配得上
    out = {}
    for n, c in cells.items():                            # 触发器按它驱动的寄存器起名
        q = c["connections"].get("Q", [None])[0]
        n = f"{label[q]}_reg" if q in label else n
        while n in out:
            n += "_"
        out[n] = c
    return {"attributes": {"top": "1"}, "top": top, "ports": ports, "netnames": names, "cells": out}


def back_end(folder: Path, fe: str, top: str, script: str, targets) -> list[dict | str]:
    """挑单元：一个 ABC 进程，同一份脚本、几个目标一次做完。结果按脚本的内容存起来，再要时直接读。"""
    shell = json.loads((folder / f"{fe}.json").read_text(encoding="utf-8"))
    shell["need"] = [int(x[1:]) for x in next(l for l in (folder / f"{fe}.blif").read_text(encoding="utf-8").split("\n") if l.startswith(".outputs")).split()[1:]]
    want = []
    for t in targets:
        lines = "; ".join(x.replace("{D}", f"-D {t}") for x in SCRIPTS[script] if x and not x.startswith("print"))
        want.append((folder / f"be_{digest(fe, lines)}.blif", lines))
    todo = [(f, x) for f, x in want if not f.exists()]
    if todo:
        (folder / "abc.constr").write_text(f"set_driving_cell {C.PDK['drive'][0]}\nset_load {C.PDK['load_ff']}\n", encoding="utf-8")
        cmd = [f"read_lib -w {' '.join('-X ' + x for x in DONT)} {C.LIB['tt']}", "read_constr abc.constr"]
        steps = [x for x in SCRIPTS[script] if x and not x.startswith("print")]
        same = next((i for i, x in enumerate(steps) if "{D}" in x), len(steps))
        if same < len(steps) and not steps[same].startswith("upsize"):                  # 挑单元时就要看目标的，每个目标从头做
            same = 0
        cmd += [f"read_blif {fe}.blif", *steps[:same], "save"] if same else []           # 和目标无关的前一段只做一次
        for f, x in todo:
            cmd += ["load" if same else f"read_blif {fe}.blif", *x.split("; ")[same:], f"write_blif {f.name}.{os.getpid()}"]
        name = f"{todo[0][0].stem}.{os.getpid()}.abc"
        (folder / name).write_text("\n".join(cmd) + "\n", encoding="utf-8")
        r = subprocess.run(["yosys-abc", "-f", name], cwd=folder, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
        for f, _ in todo:
            tmp = folder / f"{f.name}.{os.getpid()}"
            if tmp.exists():
                tmp.replace(f)
        (folder / name).unlink()
    return [assemble(shell, f.read_text(encoding="utf-8"), top) if f.exists() else f"{script} 没有做成" for f, _ in want]


def one(job: tuple) -> list:
    folder, fe, top, how, script, targets, clock = job
    out = []
    for t, m in zip(targets, back_end(folder, fe, top, script, targets)):
        out.append(m if isinstance(m, str) else {"how": f"{script}{' ' + how if how else ''} {t}", "net": m, "area": C.area(m), "delay": J.timing(m, clock=clock), "cells": len(m["cells"])})
    return out


def sweep(name: str, sources, top: str, targets=(300, 700, 1000, 1500, 2500, 5000, 100000), fronts=("", "noabc"), scripts=None, defs: str = "", params: dict | None = None, icg: bool = False,
          clock: str = "clk", jobs: int = 0) -> list[dict]:
    """全部试一遍，去掉一样的结果。每一行的 runs 记着做成了几次；什么都不改就是 (43 × 7 + 1) × 2 = 604。"""
    sources = [sources] if isinstance(sources, str) else list(sources)
    folder = OUT / name
    folder.mkdir(parents=True, exist_ok=True)
    todo = []
    for how in fronts:
        fe = front_end(folder, sources, top, how, defs, params, icg)
        todo += [(folder, fe, top, how, s, targets if s not in TARGETLESS else targets[:1], clock) for s in scripts or SCRIPTS]
    with cf.ProcessPoolExecutor(jobs or int(os.environ.get("SWEEP_JOBS", "2")), initializer=os.nice, initargs=(5,)) as ex:
        got = [r for rs in ex.map(one, todo) for r in rs]
    bad, good = [g for g in got if isinstance(g, str)], [g for g in got if not isinstance(g, str)]
    if bad:                                               # 做不成要说出来：不说，工具一方就悄悄少了几份
        print(f"{name}：{len(bad)} 次没有做成（" + "，".join(sorted(set(bad))) + "）", file=sys.stderr)
    out, seen = [], set()
    for r in good:
        k = (round(r["area"], 2), round(r["delay"]))
        if k not in seen:
            seen.add(k)
            out.append({**r, "runs": len(good)})
    return out
