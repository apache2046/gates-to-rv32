"""工具这一边，尽量给它最好的机会：一个熟悉 Yosys 和 ABC 的人会去试的设置，都替它试一遍。

    rows = sweep("add32", ["asic/hand/gate/rtl/add32.sv"], "add32", targets=[900, 1200, 2000])
    m    = synth("add32", […], "add32", front="ks", recipe="speed", target=1000)

配方（recipe）：area、speed 是课程自己的两份（tools/asic.py）；keep 不重新组织逻辑；
                A0 – A4、D0 – D4 是 LibreLane 自带的十种策略（AREA 0 – 4、DELAY 0 – 4），命令照它的 construct_abc_script.py 写出来；
                OS 是 OpenROAD-flow-scripts 图快的那一份；DS 用上 ABC 的 &deepsyn，花时间图小；MA、MB 用只看面积的 map -a。
                目标要给到很松（100 ns）的那一头：不给目标或者给得紧，ABC 会挑又大又不快的单元。
                上面这些都先把逻辑重新组织一遍，或者只为了快而映射。下面这些相反，照式子写的样子映射，只图小：
                K5、K9 用 amap（K9 的返工次数多得多）；末尾的 x 表示不认异或，异或由更小的门拼，中间结果就有机会合用；
                C9、C9x 先算出一些等价的写法（dch）再 amap；T2、T5 映射完了拆开再映射，一共两遍、五遍；M1 是 map -a；N2、N3 是 &nf 放宽延迟；
                E1、E2、E5 用 emap，只有它会自己用两个输出的单元（全加器、半加器）；
                K3、K7、K8 也照式子的样子映射，但是图快：映射完了插缓冲器、调大小。C5 是 C9 加上同样的收尾，给整颗处理器用。
前半段（front）：""（默认 Brent-Kung）、sklansky、ks、hc 换加法器的进位树；fa 用库里的全加器压缩加数（再加 raw：不把多余的换回式子，只是为了看看那样有多差）；rca 加法也用一串全加器；booth 乘法用 Booth 编码；nomux 不许用现成的选择器单元；可以用 + 连起来，如 "booth+fa"。
apart：大设计照常压平，只有这几个模块留着边界，单独交给 ABC（配方和别处一样），最后再并进去。
分块（blocks）：给出几个子模块的名字，每一块单独交给 ABC，最后才并成一份网表；recipe 可以写成 "K5/A1"，一块一种，次序和名字相同。
"""
from __future__ import annotations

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
import asic  # noqa: E402  (tools/)
import pdks  # noqa: E402
from env import tool_env  # noqa: E402

ROOT, OUT = C.ROOT, HERE / "build" / "rival"
MAPS = {"sklansky": "+/choices/sklansky.v", "ks": "+/choices/kogge-stone.v", "hc": "+/choices/han-carlson.v", "fa": str(HERE / "maps/fa.v"), "rca": str(HERE / "maps/rca.v")}


def _plain() -> dict[str, list[str]]:
    """照式子映射、只图小的几种。都是 ABC 自带的命令，选项的意思见 amap -h、emap -h。"""
    full, xor = "amap -m -F 200 -A 200 -C 5000", "amap -m -x -F 200 -A 200 -C 5000"
    again = lambda n: ["strash", *[full, "topo", "strash", "dch"] * (n - 1), full]
    return {"K5": ["strash", "amap -m -Q 0.1 -F 20 -A 20 -C 5000"], "K5x": ["strash", "amap -m -x -Q 0.1 -F 20 -A 20 -C 5000"], "K9": ["strash", full], "K9x": ["strash", xor],
            "C9": ["strash", "dch", full], "C9x": ["strash", "dch", xor], "T2": again(2), "T5": again(5), "M1": ["strash", "map -a"],
            "K3": ["&get -n", "&st", "&nf", "&put"], "K7": ["strash", "dch", "map -a"], "N2": ["&get -n", "&st", "&nf -p -R 1000", "&put"], "N3": ["&get -n", "&st", "&dch", "&nf -p -R 1000", "&put"],
            "E1": ["strash", "emap -a"], "E2": ["strash", "dch", "emap -a"], "E5": ["strash", "ifraig", "scorr", "dc2", "dc2", "strash", "emap -a"]}


PLAIN = _plain()
SIZED = ("K5", "K5x", "K3", "K7", "C5")                                 # 映射以后让 ABC 自己插缓冲器、调大小的


def librelane(strategy: str, d: int, fanout: int = 10) -> list[str]:
    """LibreLane 3 的十种策略（Apache-2.0）。fanout 是它给 sky130 的默认值 MAX_FANOUT_CONSTRAINT。"""
    b, rw, rwz, rf, rfz = "balance", "drw -l", "drw -l -z", "drf -l", "drf -l -z"
    resyn2 = [b, rw, rf, b, rw, rwz, b, rfz, rwz, b]
    choice = ["fraig_store", *resyn2, "fraig_store", *resyn2, "fraig_store", "fraig_restore"]
    choice2 = ["fraig_store", b, "fraig_store", *resyn2, "fraig_store", *resyn2, "fraig_store", *resyn2, "fraig_store", "fraig_restore"]
    old_dly, new_area = "map -p -B 0.2 -A 0.9 -M 0", "amap -m -Q 0.1 -F 20 -A 20 -C 5000"
    if strategy == "A3":
        return ["strash", "dch", "map -B 0.9", "topo", "stime -c", f"buffer -c -N {fanout}", "upsize -c", "dnsize -c", "stime -p"]
    if strategy == "OS":                                               # OpenROAD-flow-scripts 的 abc_speed_gia_only.script，后面照样插缓冲、调大小
        return ["&get -n", "&st", "&dch -r", "&nf", *["&st", "&syn2", "&if -g -K 6", "&synch2 -r", "&nf"] * 5, "&put", "topo", "stime -c", f"buffer -c -N {fanout}", f"upsize -D {d}", f"dnsize -D {d}", "stime -p"]
    if strategy in ("MA", "MB"):                                       # 只看面积的映射 map -a；MB 先重新组织一遍逻辑。大小号留给 tune.py
        return ["strash", *(["ifraig", "scorr", "dc2", "dc2", "strash"] if strategy == "MB" else []), "dch", "map -a", "topo", "stime -p"]
    if strategy == "DS":                                               # ABC 里最肯花时间的化简，只图小
        return ["&get -n", "&st", "&deepsyn -T 8", "&dch -f", f"&nf -D {d}", "&put", f"buffer -N {fanout}", f"upsize -D {d}", f"dnsize -D {d}", "stime -p"]
    if strategy == "D4":
        return ["&get -n", "&st", "&dch", "&nf", *["&st", "&syn2", "&if -g -K 6", "&synch2", "&nf"] * 5, "&put", f"buffer -c -N {fanout}", "topo", "stime -c", "upsize -c", "dnsize -c", "stime -p"]
    if strategy == "K8":
        return ["strash", f"map -B 0.9 -D {d}", "topo", "stime -c", f"buffer -c -N {fanout}", "upsize -c", "dnsize -c", "stime -p"]
    if strategy in PLAIN or strategy == "C5":
        o = PLAIN["C9" if strategy == "C5" else strategy]
        return [*o, "topo", *([f"buffer -N {fanout}", f"upsize -D {d}", f"dnsize -D {d}"] if strategy in SIZED else []), "stime -p"]
    small = strategy[0] == "A"
    o = ["fx", "mfs", "strash", rf, *(choice2 if strategy == "A2" else resyn2), f"retime -D {d} -M {5 if small or strategy == 'D3' else 6}", "scleanup"]
    o += choice if strategy in ("A4", "D2") else choice2 if strategy != "D0" else []
    o += [new_area if small or strategy == "D3" else old_dly]
    o += {"A1": [*choice2, new_area], "A2": [*choice2, new_area], "D1": [*choice2, "map"], "D2": [*choice, "map"], "D3": [*choice2, old_dly]}.get(strategy, [])
    return o + [f"retime -D {d}", "&get -n", "&st", "&dch", "&nf", "&put", f"buffer -N {fanout}", f"upsize -D {d}", f"dnsize -D {d}", "stime -p"]


def recipe_text(recipe: str, target: int) -> str:
    if recipe == "keep":
        return J.keep_structure(recipe, target)
    if recipe in ("area", "speed"):
        return J.STANDARD(recipe, target)
    return "\n".join(librelane(recipe, target)) + "\n"


def synth(name: str, sources, top: str, front: str = "", recipe: str = "speed", target: int = 1000, params: dict | None = None, defs: str = "", blocks: tuple = (), apart: tuple = ()) -> dict:
    P, src = C.PDK, [ROOT / s for s in ([sources] if isinstance(sources, str) else sources)]
    parts = [x for x in front.split("+") if x]
    lib = os.path.relpath(C.LIB["tt"], OUT)
    each = recipe.split("/") if "/" in recipe else [recipe] * max(1, len(blocks))
    abc, constr = "\n%\n".join(recipe_text(r, target) for r in each) if blocks else recipe_text(recipe, target), f"set_driving_cell {P['drive'][0]}\nset_load {P['load_ff']}\n"
    seq = " ".join(f"-dont_use {P['prefix']}{x}" for x in ("lpflow*", "clk*", "edf*", "probe*", *(("mux*",) if "nomux" in parts else ())))
    maps = "".join(f" -extra-map {MAPS[x]}" for x in parts if x in MAPS)
    ys = [f"read_liberty -lib -ignore_miss_func {lib}", f"read_verilog -sv {defs} " + " ".join(os.path.relpath(s, OUT) for s in src)]
    if params:
        ys += ["chparam " + " ".join(f"-set {k} {v}" for k, v in params.items()) + f" {top}"]
    if apart:
        ys += [f"hierarchy -top {top}", "setattr -mod -set keep_hierarchy 1 " + " ".join(apart)]
    script = lambda i, sel="": f"abc -liberty {lib} -constr TAG.constr -script TAG{i}.abc {seq}{sel}"
    ys += [f"synth -top {top}" + ("" if blocks else " -flatten") + (" -booth" if "booth" in parts else "") + (" -noabc" if recipe != "area" else "") + maps,
           *([f"techmap -map {HERE / 'maps/fa_back.v'} t:sky130_fd_sc_hd__fa_1", "simplemap", "opt -full"] * 6 if {"fa", "rca"} & set(parts) and "raw" not in parts else []),       # 一轮化简又会露出新的常数，来回六遍
           f"dfflibmap -liberty {lib} {seq}", "opt_merge", *([script(f"_{i}", f" {x}") for i, x in enumerate(blocks)] + ["flatten"] if blocks else [script("")]), *(["setattr -mod -unset keep_hierarchy " + " ".join(apart), "flatten"] if apart else []), "opt_clean -purge", "setundef -zero",
           f"hilomap -singleton -hicell {P['tie'][0]} -locell {P['tie'][1]}", "opt_clean -purge", f"rename -wire -suffix _reg " + " ".join(f"t:{P['prefix']}{x}" for x in P["seq"]), "write_json TAG.json"]
    key = hashlib.sha256(("\n".join(ys) + abc + constr + "".join(s.read_text(encoding="utf-8") for s in src) + "".join(Path(MAPS[x]).read_text(encoding="utf-8") for x in parts if x in ("fa", "rca")) + ((HERE / "maps/fa_back.v").read_text(encoding="utf-8") if {"fa", "rca"} & set(parts) else "")).encode()).hexdigest()[:16]
    OUT.mkdir(parents=True, exist_ok=True)
    tag = f"{top}_{front.replace('+', '-') or 'bk'}_{recipe.replace('/', '-')}_{target}_{key}"
    js = OUT / f"{tag}.net"
    if not js.exists():
        done, tag = js, f"{tag}-{os.getpid()}"                         # 两个进程可能同时要同一份，各写各的文件
        (OUT / f"{tag}.constr").write_text(constr, encoding="utf-8")
        for i, x in enumerate(abc.split("\n%\n") if blocks else [abc]):
            (OUT / (f"{tag}_{i}.abc" if blocks else f"{tag}.abc")).write_text(x, encoding="utf-8")
        (OUT / f"{tag}.ys").write_text("\n".join(ys).replace("TAG", tag) + "\n", encoding="utf-8")
        r = subprocess.run(["yosys", "-q", "-l", f"{tag}.log", "-s", f"{tag}.ys"], cwd=OUT, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        if r.returncode:
            raise RuntimeError(f"{tag}：{r.stdout[-600:]}")
        mods = json.loads((OUT / f"{tag}.json").read_text(encoding="utf-8"))["modules"]
        m = next(x for x in mods.values() if int(str(x["attributes"].get("top", "0")), 2))
        left = {c["type"] for c in m["cells"].values() if c["type"] not in C.INFO}
        if left:
            raise RuntimeError(f"{tag}：还有没有换成库单元的东西 {left}")
        net = {"attributes": {"top": "1"}, "top": top, "ports": m["ports"], "netnames": {k: {"bits": v["bits"], "hide_name": 0} for k, v in m["netnames"].items() if not v.get("hide_name")},
               "cells": {n.replace("\\", ""): {"type": c["type"], "connections": c["connections"]} for n, c in m["cells"].items()}}
        tmp = OUT / f"{tag}.tmp"
        tmp.write_text(json.dumps(net), encoding="utf-8")
        tmp.replace(done)
        (OUT / f"{tag}.json").unlink()
    return json.loads(js.read_text(encoding="utf-8"))


RECIPES = ("area", "speed", "keep", "A0", "A1", "A2", "A3", "A4", "D0", "D1", "D2", "D3", "D4", "OS", "DS", "MA", "MB", *PLAIN, "K8")
NO_TARGET = ("A3", "D4", "MA", "MB", *(r for r in PLAIN if r not in SIZED))      # 这几种的命令里没有目标延迟


def sweep(name: str, sources, top: str, targets=(1000, 2000), fronts=("", "sklansky", "ks", "hc"), recipes=RECIPES, **k) -> list[dict]:
    out, seen = [], set()
    for f in fronts:
        for r in recipes:
            for t in targets if r not in NO_TARGET else targets[:1]:
                m = synth(name, sources, top, f, r, t, **k)
                h = hashlib.sha256(json.dumps(sorted((c["type"], sorted(map(str, c["connections"].items()))) for c in m["cells"].values())).encode()).hexdigest()
                if h not in seen:
                    seen.add(h)
                    out.append({"how": f"{f or 'bk'} {r} {t}", "net": m, "area": C.area(m), "delay": J.timing(m), "cells": len(m["cells"])})
    return out
