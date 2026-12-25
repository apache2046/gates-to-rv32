#!/usr/bin/env python3
"""把一个设计综合成标准单元，再把结果整理成看得懂的几行。asic/Makefile 里的目标都调用它。

    python3 tools/asic.py list                      能综合哪些设计（登记在 asic/designs.txt，每个一行）
    python3 tools/asic.py synth alu                 综合，打印面积、单元、最长的组合路径
    python3 tools/asic.py steps alu                 同上，并列出每走一步之后的面积和延迟
    python3 tools/asic.py script alu / net alu      打印运行的 Yosys 脚本（路径缩短过）/ 门级网表里的头几个单元
    python3 tools/asic.py menu alu                  允许用的单元从一种加到全部，面积和延迟怎样变
    python3 tools/asic.py corners core_trap         同一份网表，放到慢、典型、快三个工艺角下各算一遍时序
    python3 tools/asic.py tree core_trap            保留层次再综合一遍，看每个模块占多少面积
    python3 tools/asic.py compare alu regfile …     几个设计放在一张表里；还没有写好的设计会标出来
    python3 tools/asic.py equiv alu                 证明综合出来的网表和 RTL 是同一个电路（--break 先故意改坏一个单元）
    python3 tools/asic.py sram                      开源的 SRAM 硬宏有多大；加 --kib 64 --max-mm2 2：拼出这么大的存储器要多少面积，够不够
    python3 tools/asic.py memcost                   16 到 256 个字的存储器，用触发器、触发器加时钟门控、锁存器各要多大（要跑一阵）
    python3 tools/asic.py ports                     32 × 32 位的寄存器堆，读写口从 1 读 1 写加到 8 读 4 写
    python3 tools/asic.py synth core_trap --min-mhz 50 --max-area 120000      综合完和指标比，不满足就以失败退出

synth / steps / tree / compare 的开关：
    --pdk sky130|ics55|ihp   --corner tt|ss|ff      用哪个工艺库、哪个工艺角
    --recipe area|speed      综合的配方：area 是 Yosys 自带的做法，图省面积；speed 先把逻辑重排成级数最少的样子，图快
    --target 皮秒            交给 ABC 的目标延迟（默认 1000，故意定得够不着）
    --only "inv nand2 nor2"  组合逻辑只许用这几种单元（反相器和缓冲器总是可以用）
    --adder ks|sklansky|han-carlson   加法器的进位网络换一种（默认是 Yosys 的 Brent-Kung）
    --icg                    共用一个写使能的触发器，合用一个时钟门控单元（默认是每一位前面放一个二选一）
    --enflop                 写使能改用库里自带使能的触发器
    --set WORDS=64           改顶层模块的参数，可以写几次
    --cells / --path         列出用到的全部单元 / 最长路径的每一级
    --json                   给脚本用；--fresh 不用上次的结果；--where 只打印网表的路径
    --netlist                tree：保留层次的网表也写成文件（按模块分功耗时要用）

产物都在 asic/build/，名字里写明了设计和开关：X.ys 是运行的 Yosys 脚本（可以自己拿去跑），X.v 是门级网表，X.log 是日志，X.json 是摘要。
源文件、工艺库、工具版本和开关都没有变时，直接用上次的结果。
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import libview  # noqa: E402
import netcmp  # noqa: E402
import netsta  # noqa: E402
import pdks  # noqa: E402
from env import ROOT, tool_env  # noqa: E402

ASIC = ROOT / "asic"
OUT = ASIC / "build"
VERSION = 12                                  # 本文件生成脚本的办法变了就加一，旧结果作废
ADDERS = {"ks": "kogge-stone", "sklansky": "sklansky", "han-carlson": "han-carlson"}
SPEED = {"tt": "典型", "ss": "慢", "ff": "快"}
# 时序单元的功能名 → 说明
WHAT = {"dfxtp": "普通 D", "dfxbp": "普通 D，带反相输出", "dfrtp": "异步复位", "dfrbp": "异步复位，带反相输出", "dfstp": "异步置位", "edfxtp": "带使能",
        "edfxbp": "带使能，带反相输出", "dlxtp": "锁存器", "dlxtn": "锁存器，低电平透明", "dlclkp": "时钟门控", "dfrbpq": "带异步复位", "dlhq": "锁存器", "dllrq": "锁存器，低电平透明",
        "lgcp": "时钟门控", "DFFQ": "普通 D", "EDFFQ": "带使能", "DFFRNQ": "异步复位", "DFFSNQ": "异步置位", "DFFKRNQ": "同步复位", "DFFXQ": "输入带二选一",
        "LATQ": "锁存器", "LATNQ": "锁存器，低电平透明", "CKGT": "时钟门控", "sdfxtp": "扫描", "SDFFQ": "扫描"}


# ───────────────────────── 设计登记表 ─────────────────────────
class Design:
    def __init__(self, name: str, top: str, files: list[str], opts: list[str], note: str):
        self.name, self.top, self.files, self.opts, self.note = name, top, files, opts, note
        self.defs = [o for o in opts if o.startswith("-D") or o.startswith("-I")]
        self.params = dict(o.split("=", 1) for o in opts if re.match(r"^[A-Z]\w*=", o))
        self.keep = next((int(o[5:]) for o in opts if o.startswith("keep=")), 0)
        self.drop = [w for o in opts if o.startswith("drop=") for w in o[5:].split(",")]
        self.hide = [w for o in opts if o.startswith("hide=") for w in o[5:].split(",")]
        self.slang = "front=slang" in opts

    def paths(self, pdk: str) -> list[Path]:
        out: list[Path] = []
        for f in self.files:
            f = f.replace("{pdk}", pdk)
            hits = sorted(ROOT.glob(f)) if "*" in f else [ROOT / f]
            out += hits or [ROOT / f]
        return list(dict.fromkeys(out))                       # 用 * 列出来的和单独写的重复了，只留第一次

    def missing(self, pdk: str = "sky130") -> list[str]:
        return [str(p.relative_to(ROOT)) if ROOT in p.parents else str(p) for p in self.paths(pdk) if not p.exists()]


def designs(table: Path | None = None) -> dict[str, Design]:
    """asic/designs.txt：“名字 | 顶层模块 | 源文件 | 宏、参数 | 说明”；“@组名 = 文件 …” 给一组文件起名。"""
    out, groups = {}, {}
    for line in (table or ASIC / "designs.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        m = re.match(r"^@(\w+)\s*=\s*(.*)$", line)
        if m:
            groups[m.group(1)] = m.group(2).split()
            continue
        cols = [c.strip() for c in line.split("|")]
        if len(cols) != 5:
            sys.exit(f"asic/designs.txt 这一行不是五列：{line}")
        files: list[str] = []
        for f in cols[2].split():
            files += groups[f[1:]] if f.startswith("@") else [f]
        out[cols[0]] = Design(cols[0], cols[1], files, cols[3].split(), cols[4])
    return out


# ───────────────────────── 生成脚本 ─────────────────────────
def abc_script(recipe: str, target: int) -> str:
    """交给 ABC 的命令。每个阶段之后都让它报一次数（print_stats 或 stime），steps 子命令就是从日志里把这些数捡出来。"""
    d = f"-D {target}"
    if recipe == "area":                     # 和 “abc -liberty … -constr … -D …” 自带的那一串相同，只多了报数的命令
        lines = ["strash", "print_stats", "&get -n", "&fraig -x", "&put", "scorr", "dc2", "dretime", f"retime -o {d}", "strash", "print_stats",
                 "&get -n", "&dch -f", f"&nf {d}", "&put", "stime", "buffer", "stime", f"upsize {d}", "stime", f"dnsize {d}", "stime -p"]
    else:
        lines = ["strash", "print_stats", "if -g -K 6", "strash", "print_stats", "dch", f"map -B 0.9 {d}", "topo", "stime", "buffer -c", "stime", f"upsize {d}", "stime",
                 f"dnsize {d}", "stime -p"]
    return "\n".join(lines) + "\n"


# menu 子命令：允许用的组合逻辑单元，一行比一行多（反相器和缓冲器总是可以用）
MENU = {"sky130": ["nand2", "nand2 nor2", "nand2 nor2 xor2 xnor2", "nand2 nor2 xor2 xnor2 a21oi o21ai a22oi mux2", ""],
        "ihp": ["nand2", "nand2 nor2", "nand2 nor2 xor2 xnor2", "nand2 nor2 xor2 xnor2 a21oi o21ai a22oi mux2", ""],
        "ics55": ["nand2", "nand2 nor2", "nand2 nor2 xor2 xnor2", "nand2 nor2 xor2 xnor2 aoi21 oai21 aoi22 mx2", ""]}
STEPS = ["全部拆成两输入与门和反相器", "重新组织逻辑", "用库里的单元去覆盖", "给扇出大的线插缓冲", "慢路径上的单元换大号", "不着急的单元换回小号"]


def rel(p: Path) -> str:
    """脚本在 asic/ 里运行，路径写成从那里看过去的样子。"""
    return os.path.relpath(p, ASIC)


class Job:
    """一次综合：设计 + 开关。算出名字、摘要的钥匙，需要时才真的运行 Yosys。"""

    def __init__(self, d: Design, a: argparse.Namespace, hier: bool = False):
        self.d, self.hier = d, hier
        self.netlist = not hier or a.netlist         # 保留层次时多半只数面积，用不到网表文件
        self.p = pdks.get(a.pdk)
        self.corner, self.recipe, self.target, self.adder, self.icg, self.enflop = a.corner, a.recipe, a.target, a.adder, a.icg, a.enflop
        self.only = sorted(set((a.only or "").split()))
        self.params = {**d.params, **dict(s.split("=", 1) for s in (a.set or []))}
        self.lib = pdks.corner_file(self.p, self.corner)
        if not self.lib.exists():
            sys.exit(f"没有找到 {self.p['label']} 的工艺库，请先在课程根目录运行：{self.p['setup']}")
        extra = [self.p["key"], self.corner] + ([self.recipe] if self.recipe != "area" else []) + ([self.adder] if self.adder else []) \
            + (["icg"] if self.icg else []) + (["enflop"] if self.enflop else []) + ([f"d{self.target}"] if self.target != 1000 else []) + (["only-" + "-".join(self.only)] if self.only else []) \
            + [f"{k}{v}" for k, v in self.params.items() if k not in d.params or d.params[k] != v] + (["hier"] if hier else [])
        self.tag = d.name + "__" + "_".join(extra)
        self.base = OUT / self.tag

    def file(self, ext: str) -> Path:
        return self.base.with_name(self.base.name + ext)

    def dont_use(self) -> list[str]:
        pats, lib = list(self.p["dont_use"]), libview.load(self.lib)
        if not self.enflop:                  # 自带使能的触发器默认不用：一根使能线要带几十个使能脚，而 ABC 看不见这份负载，不会给它插缓冲
            pats += sorted({pdks.full_of(self.p, c["short"]) for c in lib["cells"] if c["kind"] == "ff" and libview.seq_row(c)["enable"]})
        if self.only:
            ok = {f.lower() for f in self.only} | {"inv", "buf"}
            funcs = {c["base"] for c in lib["cells"] if c["kind"] == "comb"}
            unknown = ok - {f.lower() for f in funcs}
            if unknown:
                sys.exit(f"{self.p['label']} 里没有这些组合逻辑单元：{' '.join(sorted(unknown))}")
            sep = "_*" if "_" in self.p["drive_re"] else "X*"
            pats += [f"{self.p['prefix']}{f}{sep}" for f in sorted(funcs) if f.lower() not in ok]
        return pats

    def script(self) -> str:
        d, p, lib = self.d, self.p, rel(self.lib)
        dont = " ".join(f"-dont_use {x}" for x in self.dont_use())
        files = [rel(f) for f in d.paths(p["key"])]
        o = [f"# {d.name} → {p['library']}，工艺角 {self.corner}，配方 {self.recipe}，目标延迟 {self.target} ps。由 tools/asic.py 生成。",
             f"# 自己跑一遍：在 asic/ 目录里运行  yosys -s build/{self.tag}.ys", "", "# ① 读入设计（库也读一遍，当成只有引脚的黑盒：设计里可能直接例化了库单元）"]
        o += [f"read_liberty -lib -ignore_miss_func {lib}"]
        if d.slang:
            o += [f"read_slang {' '.join(d.defs)} --top {d.top} {' '.join(files)}"]
        else:
            o += [f"read_verilog -sv {' '.join(d.defs)} {' '.join(files)}".replace("  ", " ")]
        if self.params:
            o += ["chparam " + " ".join(f"-set {k} {v}" for k, v in self.params.items()) + f" {d.top}"]
        opts = f"-top {d.top}" + ("" if self.hier else " -flatten") + (" -noabc" if self.recipe == "speed" else "") \
            + (f" -extra-map +/choices/{ADDERS[self.adder]}.v" if self.adder else "")
        if d.drop:
            o += [f"hierarchy -check -top {d.top}", "delete -output " + " ".join(f"{d.top}/o:{w}" for w in d.drop) + "    # 只给验证看的输出口，芯片里没有"]
        if d.hide:                           # 同一根线有几个名字时，Yosys 偏爱结构体的名字；去掉类型标记，它才会留下真正的寄存器名
            o += [f"hierarchy -check -top {d.top}", "setattr -unset wiretype " + " ".join(f"*/w:{w}" for w in d.hide) + "    # 只给验证看的记录，不拿它给寄存器起名"]
        o += ["", "# ② 翻译、优化，展开成和工艺无关的门和触发器"]
        if d.keep:                           # 大块的存储器在展开之前换个 Yosys 不认识的名字，躲过 memory_map，之后再换回来
            o += [f"synth {opts} -run :fine", f"setattr -set keep 1 t:$mem_v2 r:SIZE>={d.keep} %i", f"chtype -set \\big_memory t:$mem_v2 r:SIZE>={d.keep} %i",
                  f"synth {opts} -run fine:check", "chtype -set $mem_v2 t:big_memory"]
        else:
            o += [f"synth {opts}"]
        if self.icg:
            o += ["", "# 共用一个使能的触发器（至少 4 个）改由一个时钟门控单元带",
                  f"clockgate -pos {pdks.full_of(p, p['icg'])} {p['icg_pins']}" + "".join(f" -tie_lo {x}" for x in p["icg_tie"]) + " -min_net_size 4"]
        seq = " ".join(f"t:{p['prefix']}{x}{p['suffix']}" for x in p["seq"])
        o += ["", "# ③ 触发器、锁存器 → 库里的单元；它们各自带来的反相器（低有效的复位要用）合并成一个", f"dfflibmap -liberty {lib} {dont}", "opt_merge",
              "", "# ④ 组合逻辑 → 库里的单元：ABC 按 .abc 文件里的步骤做", f"abc -liberty {lib} -constr build/{self.tag}.constr -script build/{self.tag}.abc {dont}", "opt_clean -purge",
              "", "# ⑤ 收尾：常数接到库里专门的单元上；触发器按它驱动的寄存器起名", "setundef -zero", f"hilomap -singleton -hicell {p['tie'][0]} -locell {p['tie'][1]}", "opt_clean -purge",
              f"rename -wire -suffix _reg {seq}",
              "", "# ⑥ 统计，写出门级网表", f"tee -q -o build/{self.tag}.stat stat -liberty {lib}", f"write_json build/{self.tag}.net.json"]
        if self.netlist:
            o += [f"write_verilog -noattr -noexpr -nohex -nodec build/{self.tag}.v"]
        return "\n".join(o) + "\n"

    def key(self) -> str:
        h = hashlib.sha256(f"{VERSION}\0{self.tag}\0{self.script()}\0{abc_script(self.recipe, self.target)}\0{self.constr()}".encode())
        ver = ROOT / ".tools" / "oss-cad-suite" / "VERSION"
        h.update(ver.read_bytes() if ver.exists() else b"")
        st = self.lib.stat()
        h.update(f"{st.st_size}".encode())
        for f in self.d.paths(self.p["key"]):
            h.update(f.read_bytes())
        return h.hexdigest()[:24]

    def constr(self) -> str:
        return f"set_driving_cell {self.p['drive'][0]}\nset_load {self.p['load_ff']}\n"

    def run(self, fresh: bool = False) -> dict:
        miss = self.d.missing(self.p["key"])
        if miss:
            return {"name": self.d.name, "missing": miss, "note": self.d.note}
        OUT.mkdir(parents=True, exist_ok=True)
        key = self.key()
        with open(OUT / f".{self.tag}.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)                 # 两个人同时要同一个结果时，后来的等一等，直接用现成的
            js = self.file(".json")
            if not fresh and js.exists() and (not self.netlist or self.file(".v").exists()):
                s = json.loads(js.read_text(encoding="utf-8"))
                if s.get("key") == key:
                    return s
            self.file(".constr").write_text(self.constr(), encoding="utf-8")
            self.file(".abc").write_text(abc_script(self.recipe, self.target), encoding="utf-8")
            self.file(".ys").write_text(self.script(), encoding="utf-8")
            r = subprocess.run(["yosys", "-q", "-l", str(self.file(".log")), "-s", str(self.file(".ys"))], cwd=ASIC, env=tool_env(), stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
            if r.returncode:
                sys.exit(f"综合 {self.d.name} 失败：\n" + "\n".join(t for t in r.stdout.splitlines() if "ERROR" in t or "error" in t)[-1500:] + f"\n完整日志：asic/build/{self.tag}.log")
            s = self.summary()
            s["key"] = key
            tmp = js.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
            tmp.replace(js)
            self.file(".net.json").unlink(missing_ok=True)
            return s

    # ── 整理结果 ──
    def summary(self) -> dict:
        p = self.p
        lib = libview.load(self.lib)
        info = {c["name"]: c for c in lib["cells"]}
        net = json.loads(self.file(".net.json").read_text(encoding="utf-8"))["modules"]
        top = next(n for n, m in net.items() if int(str(m["attributes"].get("top", "0")), 2))
        count: dict[str, int] = {}
        mems: list[dict] = []
        tree = self._walk(net, info, top, top, count, mems)
        cells = []
        for name, n in count.items():
            base, drive = pdks.split_drive(p, pdks.short_of(p, name))
            cells.append({"cell": pdks.short_of(p, name), "base": base, "drive": drive, "count": n, "area": n * (info[name]["area"] or 0), "kind": info[name]["kind"]})
        cells.sort(key=lambda c: (-c["count"], c["cell"]))
        seq = [c for c in cells if c["kind"] in ("ff", "latch", "cg")]
        kinds: dict[str, int] = {}
        for c in seq:
            kinds[c["base"]] = kinds.get(c["base"], 0) + c["count"]
        ge = info[pdks.full_of(p, p["nand"])]["area"]
        s = {"name": self.d.name, "note": self.d.note, "tag": self.tag, "pdk": p["key"], "corner": self.corner, "recipe": self.recipe, "target": self.target, "cells": cells,
             "n_cells": sum(c["count"] for c in cells), "area": sum(c["area"] for c in cells), "seq_area": sum(c["area"] for c in seq),
             "n_seq": sum(c["count"] for c in seq), "n_ff": sum(c["count"] for c in seq if c["kind"] == "ff"),
             "flops": [{"cell": k, "what": WHAT.get(k, ""), "count": v} for k, v in sorted(kinds.items(), key=lambda kv: -kv[1])],
             "memories": mems, "mem_bits": sum(m["bits"] for m in mems), "tree": tree, "verilog": f"asic/build/{self.tag}.v"}
        s["kge"] = s["area"] / ge / 1000
        s.update(parse_abc(self.file(".log").read_text(encoding="utf-8", errors="replace")))
        sta = None if self.hier else netsta.analyze(net[top], lib, p)["path"]      # 最慢的路径自己算：ABC 只看得见组合逻辑，不知道触发器那一头有多重
        s["path"] = sta
        s["delay_ps"], s["levels"] = (sta["logic_ps"], sta["levels"]) if sta else (0.0, 0)
        if sta and s["n_ff"]:
            s["period_ps"], s["fmax_mhz"] = sta["need_ps"], 1e6 / sta["need_ps"]
        return s

    def _walk(self, net: dict, info: dict, mod: str, inst: str, count: dict[str, int], mems: list[dict]) -> dict:
        """从顶层往下走：每个模块自己用了哪些库单元（分成时序和组合两份），以及它的下级。"""
        node = {"inst": inst, "module": tidy(mod), "own": 0.0, "own_seq": 0.0, "kids": []}
        for name, c in net[mod]["cells"].items():
            t = c["type"]
            if t in info:
                count[t] = count.get(t, 0) + 1
                a = info[t]["area"] or 0
                node["own"] += a
                if info[t]["kind"] in ("ff", "latch", "cg"):
                    node["own_seq"] += a
            elif t == "$mem_v2":
                k = c["parameters"]
                num = lambda q: int(str(k[q]), 2)
                rd, wr = num("RD_PORTS"), num("WR_PORTS")
                m = {"inst": f"{inst}.{k.get('MEMID', name)}".replace("\\", ""), "words": num("SIZE"), "width": num("WIDTH"), "bits": num("SIZE") * num("WIDTH"), "ports": f"{rd} 读 {wr} 写"}
                mems.append(m)
                node.setdefault("mems", []).append(m)
            elif t in net:
                node["kids"].append(self._walk(net, info, t, name.replace("\\", ""), count, mems))
        node["area"] = node["own"] + sum(k["area"] for k in node["kids"])
        node["seq"] = node["own_seq"] + sum(k["seq"] for k in node["kids"])
        node["kids"].sort(key=lambda k: -k["area"])
        return node


def tidy(name: str) -> str:
    """$paramod\\regfile\\BYPASS=1'1 → regfile"""
    m = re.match(r"^\$paramod(?:\$[0-9a-f]+)?\\([^\\]+)", name)
    return m.group(1) if m else name.replace("\\", "")


def parse_abc(text: str) -> dict:
    """ABC 的日志：每个阶段报的数。层次化综合时 ABC 每个模块跑一遍，取延迟最大的那一遍。"""
    text, best = re.sub(r"\x1b\[[0-9;]*m", "", text), []
    for run in re.split(r"ABC: \+ read_blif ", text)[1:]:
        st = []
        for m in re.finditer(r"ABC: (?:netlist\s*: i/o =\s*\d+/\s*\d+\s+lat =\s*\d+\s+and =\s*(\d+)\s+lev =\s*(\d+))|ABC: WireLoad = .*?Gates =\s*(\d+).*?Area =\s*([\d.]+).*?Delay =\s*([\d.]+) ps", run):
            st.append({"and": int(m.group(1)), "lev": int(m.group(2))} if m.group(1) else {"gates": int(m.group(3)), "area": float(m.group(4)), "delay": float(m.group(5))})
        if st and "delay" in st[-1] and (not best or st[-1]["delay"] > best[-1]["delay"]):
            best = st
    return {"steps": best, "abc_ps": best[-1]["delay"] if best else 0.0}


# ───────────────────────── SRAM 硬宏 ─────────────────────────
def srams(p: dict) -> list[dict]:
    """sky130：两个 OpenRAM 生成的宏（LEF 的外形 + 配置文件，配置只当文本读）；ihp：随 PDK 发布的 30 种宏的数据手册。"""
    out = []
    if p["key"] == "sky130":
        for d in sorted((ROOT / ".tools" / "pdk" / "sky130_sram_macros").glob("sky130_sram_*")):
            lef, cfg = d / f"{d.name}.lef", d / f"{d.name}.py"
            if not lef.is_file() or not cfg.is_file():
                continue
            w, h = map(float, re.search(r"^\s*SIZE\s+([\d.]+)\s+BY\s+([\d.]+)\s*;", lef.read_text(errors="replace"), re.M).groups())
            text = cfg.read_text(errors="replace")
            num = lambda key: int((re.search(rf"^{key}\s*=\s*(\d+)", text, re.M) or [0, 0])[1])
            out.append({"name": d.name, "words": num("num_words"), "width": num("word_size"), "rw": num("num_rw_ports"), "r": num("num_r_ports"), "size": [w, h], "area": w * h, "access_ns": None})
    elif p["key"] == "ihp":
        for f in sorted((p["dir"] / "sram").glob("RM_IHPSG13_*.txt")):
            t = f.read_text(encoding="latin-1")
            words, width = map(int, re.search(r"Size\s*:\s*(\d+) words x (\d+) bits", t).groups())
            h, w, area = map(float, re.search(r"Area \(h x w\)\s*:\s*([\d.]+) x ([\d.]+) = ([\d.]+)", t).groups())
            acc = [float(x.split("|")[-3]) for x in re.findall(r"^\| Clock to Data Out.*$", t, re.M)]
            out.append({"name": f.stem, "words": words, "width": width, "rw": int(re.search(r"Number of Ports\s*:\s*(\d+)", t).group(1)), "r": 0, "size": [w, h], "area": area,
                        "access_ns": max(acc) if acc else None})
    for m in out:
        m["bits"] = m["words"] * m["width"]
        m["per_bit"] = m["area"] / m["bits"]
        m["ports"] = f"{m['rw']} 个读写口" + (f" + {m['r']} 个只读口" if m["r"] else "")
    return sorted(out, key=lambda m: (m["rw"], m["bits"], m["width"]))


def sram_fit(ms: list[dict]) -> tuple[float, float]:
    """面积 ≈ 固定的外围 + 每位的面积 × 位数。让相对误差的平方和最小（大小宏一视同仁）；只有两个宏时就是过两点的直线。"""
    w = [1 / m["area"] ** 2 for m in ms]
    s = lambda f: sum(a * f(m) for a, m in zip(w, ms))
    n, sx, sy = sum(w), s(lambda m: m["bits"]), s(lambda m: m["area"])
    k = (n * s(lambda m: m["bits"] * m["area"]) - sx * sy) / (n * s(lambda m: m["bits"] ** 2) - sx * sx)
    return (sy - k * sx) / n, k


def mem_estimate(p: dict, bits: int) -> float | None:
    ms = [m for m in srams(p) if m["rw"] == 1]
    if len(ms) < 2:
        return None
    fixed, per = sram_fit(ms)
    return fixed + per * bits


def sram_bank(p: dict, kib: int) -> dict:
    """用哪一种宏拼出 kib KiB、一次读写 32 位的存储器最省：并排凑够 32 位，再一排排凑够字数。"""
    words, best = kib * 1024 // 4, None
    for m in srams(p):
        if m["width"] <= 32 and 32 % m["width"] == 0:
            n = (32 // m["width"]) * -(-words // m["words"])
            if best is None or n * m["area"] < best["area"]:
                best = {"macro": m["name"], "count": n, "area": n * m["area"]}
    return best


# ───────────────────────── 打印 ─────────────────────────
def head(s: dict) -> None:
    p = pdks.get(s["pdk"])
    print(f"{s['name']}（{s['note']}）→ {p['library']}，{p['node']}，工艺角 {s['corner']}（{SPEED[s['corner']]}：{p['cond'][s['corner']]}）" + (f"，配方 {s['recipe']}" if s["recipe"] != "area" else ""))


def print_synth(s: dict, a: argparse.Namespace) -> None:
    p = pdks.get(s["pdk"])
    head(s)
    print(f"标准单元 {s['n_cells']:,} 个，面积 {s['area']:,.0f} µm²（{s['area'] / 1e6:.4f} mm²，边长 {s['area'] ** 0.5:.0f} µm 的正方形；{s['kge']:.1f} 千门当量）")
    if s["n_seq"]:
        what = "，".join(f"{f['cell']} × {f['count']}" + (f"（{f['what']}）" if f["what"] else "") for f in s["flops"])
        print(f"其中时序单元 {s['n_seq']:,} 个，占面积的 {100 * s['seq_area'] / s['area']:.0f}%：{what}")
    for m in s["memories"]:
        est = mem_estimate(p, m["bits"])
        print(f"存储器 {m['inst']}：{m['words']} × {m['width']} 位，{m['ports']}，没有算进上面的面积" + (f"；做成 SRAM 宏约 {est:,.0f} µm²" if est else ""))
    shown = s["cells"] if a.cells else s["cells"][:5]
    print(("用到的单元：" if a.cells else f"用得最多的（共 {len(s['cells'])} 种）：") + "，".join(f"{c['cell']} × {c['count']}" for c in shown))
    q = s["path"]
    if q and a.path:
        print("\n" + netsta.show({"path": q}))
        if s["n_ff"]:
            print(f"ABC 自己报的最长组合路径是 {s['abc_ps']:,.0f} ps：它看不见触发器那一头的负载")
    elif q:
        print(f"最慢的路径：{q['from']} → {q['to']}，{q['levels']} 级单元")
        print((netsta.budget(q) if s["n_ff"] else f"{q['need_ps']:,.0f} ps") + "（没有算连线和时钟树）")


def print_steps(s: dict, a: argparse.Namespace) -> None:
    head(s)
    rows = []
    for k, st in enumerate(s["steps"]):
        what = STEPS[k] if k < len(STEPS) else ""
        if "and" in st:
            rows.append([str(k + 1), what, f"{st['and']:,} 个与门", "", f"{st['lev']} 级"])
        else:
            rows.append([str(k + 1), what, f"{st['gates']:,} 个单元", f"{st['area']:,.0f} µm²", f"{st['delay']:,.0f} ps"])
    print(libview.table(["步", "做什么", "规模", "面积", "最长路径"], rows, right={2, 3, 4}, indent=""))


def print_script(job: Job) -> None:
    """实际运行的脚本，只把长路径缩成 $LIB、把一长串 -dont_use 缩成一个。"""
    lib, dont = rel(job.lib), " ".join(f"-dont_use {x}" for x in job.dont_use())
    for line in job.script().replace(dont, "-dont_use …").replace(lib, "$LIB").replace(f"build/{job.tag}", "build/X").splitlines()[3:]:
        print(re.sub(r"^(rename -wire -suffix _reg t:\S+) .*", r"\1 …", line))


def print_net(s: dict, count: int, find: str) -> None:
    """门级网表里的头几个单元，每个写成一行；--find 只打印接着某根线的单元。带转义的名字（\\regs[0] [5]）写回平常的样子。"""
    text = (ROOT / s["verilog"]).read_text(encoding="utf-8")
    cells = re.findall(r"^  (\w+) (\S+)\s*\(\n(.*?)\n  \);", text, re.M | re.S)
    plain = lambda x: re.sub(r"\\(\S+) ", r"\1", x + " ").strip()
    rows = [(t, plain(inst), [plain(x.strip()) for x in pins.splitlines()]) for t, inst, pins in cells]
    if find:
        rows = [(re.sub(r"^\w+?__|_9TSVT$|^sg13g2_", "", r[0]), *r[1:]) for r in rows if any(f"({find})" in x for x in r[2])]
    for t, inst, pins in rows[:None if find else count]:
        print(f"  {t} {inst} (" + " ".join(pins) + ");")
    print(f"  （接着 {find} 的一共 {len(rows)} 个单元）" if find else f"  …（一共 {len(cells):,} 个）")


def print_menu(rows: list[tuple[str, dict]]) -> None:
    out, before = [], set()
    for only, s in rows:
        used, new = s["cells"], [w for w in only.split() if w not in before]
        what = "，".join(f"{c['cell']}×{c['count']}" for c in used[:3 if len(used) <= 3 else 2]) + ("" if len(used) <= 3 else " …")
        out.append([("+ " if before else "") + " ".join(new) if only else "全部", str(len(used)), f"{s['n_cells']:,}", f"{s['area']:,.0f}" if s["area"] > 100 else f"{s['area']:.2f}", str(s["levels"]),
                    f"{s['delay_ps']:,.0f}", what])
        before |= set(new)
    print(libview.table(["许用的组合单元", "种类", "个数", "面积 µm²", "级数", "延迟 ps", "用得最多的"], out, right={1, 2, 3, 4, 5}, indent=""))
    print("反相器和缓冲器总是可以用")


WORDS = (16, 32, 64, 128, 256)
WAYS = [("触发器", "ram_ff", False), ("触发器 + 时钟门控", "ram_ff", True), ("锁存器", "ram_latch", False)]
PORTS = [(1, 1), (2, 1), (4, 2), (6, 3), (8, 4)]


def variant(d: Design, a: argparse.Namespace, sets: list[str], icg: bool) -> dict:
    b = argparse.Namespace(**vars(a))
    b.set, b.icg = sets, icg
    return Job(d, b).run(a.fresh)


def memcost(book: dict[str, Design], a: argparse.Namespace) -> list[dict]:
    """字宽 32 位的单口存储器：每种做法、每个字数各综合一次。"""
    out = []
    for name, d, icg in WAYS:
        for w in WORDS:
            s = variant(book[d], a, [f"WORDS={w}"], icg)
            out.append({"way": name, "words": w, "bits": 32 * w, "area": s["area"], "per_bit": s["area"] / 32 / w})
    return out


def print_memcost(rows: list[dict]) -> None:
    by = {(r["way"], r["words"]): r for r in rows}
    print(libview.table(["字数 × 32 位", *(n for n, _, _ in WAYS)], [[str(w), *(f"{by[n, w]['area']:,.0f}（每位 {by[n, w]['per_bit']:.1f}）" for n, _, _ in WAYS)] for w in WORDS], right={1, 2, 3}, indent=""))
    print("单位 µm²，读口、写口、译码都算在内")


def ports(book: dict[str, Design], a: argparse.Namespace) -> list[dict]:
    out = []
    for r, w in PORTS:
        s = variant(book["rf_ports"], a, [f"R={r}", f"W={w}"], a.icg)
        out.append({"r": r, "w": w, "area": s["area"], "store": s["seq_area"], "cells": s["n_cells"]})
    return out


def print_ports(rows: list[dict]) -> None:
    base = next(x["area"] for x in rows if (x["r"], x["w"]) == (2, 1))
    print(libview.table(["读口", "写口", "面积 µm²", "其中触发器", "其余", "是 2 读 1 写的几倍"],
                        [[str(x["r"]), str(x["w"]), f"{x['area']:,.0f}", f"{x['store']:,.0f}", f"{x['area'] - x['store']:,.0f}", f"{x['area'] / base:.2f}"] for x in rows], right={0, 1, 2, 3, 4, 5}, indent=""))


def retime(job: Job, s: dict) -> dict:
    """综合只做一次，同一份网表在三个工艺角的库下各算一遍时序。"""
    out = {}
    for c in ("ss", "tt", "ff"):
        f = pdks.corner_file(job.p, c)
        if f.exists():
            q = netsta.analyze(netsta.read(ROOT / s["verilog"], f, job.d.top), libview.load(f), job.p)["path"]
            out[c] = {k: q[k] for k in ("from", "to", "need_ps", "levels")} | {"mhz": 1e6 / q["need_ps"]}
    return out


def print_corners(job: Job, s: dict, r: dict) -> None:
    print(f"{s['name']}（{s['note']}），用 {job.corner} 的库综合一次，配方 {job.recipe}，面积 {s['area']:,.0f} µm²；同一份网表：")
    print(libview.table(["工艺角", "条件", "最慢的路径 ns", "估计 MHz", "从哪到哪"],
                        [[f"{SPEED[c]} {c}", job.p["cond"][c], f"{q['need_ps'] / 1000:.2f}", f"{q['mhz']:.0f}", f"{q['from']} → {q['to']}"] for c, q in r.items()], right={2, 3}, indent=""))


def print_tree(s: dict, flat: dict, a: argparse.Namespace) -> None:
    head(s)
    rows = []

    def go(n: dict, depth: int) -> None:
        share = 100 * n["area"] / s["area"]
        rows.append(["  " * depth + n["inst"], n["module"], f"{n['area']:,.0f}", f"{share:.1f}%", f"{100 * n['seq'] / n['area']:.0f}%" if n["area"] else ""])
        for k in n["kids"]:
            if k["area"] >= 0.004 * s["area"]:
                go(k, depth + 1)
        if n["kids"] and n["own"] >= 0.004 * s["area"]:
            rows.append(["  " * (depth + 1) + "（自己的）", "", f"{n['own']:,.0f}", f"{100 * n['own'] / s['area']:.1f}%", f"{100 * n['own_seq'] / n['own']:.0f}%"])
    go(s["tree"], 0)
    print(libview.table(["实例", "模块", "面积 µm²", "占全部", "其中时序单元"], rows, right={2, 3, 4}, indent=""))
    print(f"\n保留层次综合，一共 {s['area']:,.0f} µm²；打平了综合是 {flat['area']:,.0f} µm²（{100 * (flat['area'] / s['area'] - 1):+.1f}%）")


def print_compare(rows: list[dict]) -> None:
    out = []
    for s in rows:
        if s.get("missing") or s.get("error"):
            out.append([s["name"], s["note"], "还没有这份设计" if s.get("missing") else "综合不过", "", "", "", ""])
            continue
        out.append([s["name"], s["note"], f"{s['n_cells']:,}", f"{s['n_seq']:,}", f"{s['area']:,.0f}", f"{s['kge']:.1f}", f"{s['fmax_mhz']:.0f}" if "fmax_mhz" in s else "-"])
    print(libview.table(["设计", "是什么", "标准单元", "时序单元", "面积 µm²", "千门当量", "估计 MHz"], out, right={2, 3, 4, 5, 6}, indent=""))


# ───────────────────────── 等价性检查 ─────────────────────────
def equiv(job: Job, s: dict, broken: bool) -> int:
    """RTL 和网表各自展开，按名字给触发器配对，再证明每个输出都相等（tools/netcmp.py）。"""
    p, d, net = job.p, job.d, job.file(".v")
    if broken:                                   # 模拟“手工改网表改错了一处”：把中间某个与非门换成或非门
        text = net.read_text(encoding="utf-8")
        a, b = p["prefix"] + p["nand"] + p["suffix"], p["prefix"] + p["nand"].replace("nand", "nor").replace("NAND", "NOR") + p["suffix"]
        spots = [m.start() for m in re.finditer(rf"^  {re.escape(a)} ", text, re.M)]
        at = spots[len(spots) // 2]
        inst = re.match(rf"  {re.escape(a)} (\S+)", text[at:]).group(1)
        net = job.file(".broken.v")
        net.write_text(text[:at] + text[at:].replace(a, b, 1), encoding="utf-8")
        print(f"故意改坏一处：第 {text.count(chr(10), 0, at) + 1} 行的 {pdks.short_of(p, a)}（{inst}）换成 {pdks.short_of(p, b)}")
    files = " ".join(rel(f) for f in d.paths(p["key"]))
    lib = rel(job.lib)
    gold = netcmp.prepare(ASIC, files, job.file(".gold.json"), lib if "cells/" in files else None, d.top, " ".join(d.defs), job.params)
    gate = netcmp.prepare(ASIC, rel(net), job.file(".gate.json"), lib, d.top, mapped=True)
    ok, msg = netcmp.compare(ASIC, job.base, gold, gate)
    print("\n".join(msg))
    print(f"PASS  {d.name}：网表和 RTL 等价" if ok else f"FAIL  {d.name}：网表和 RTL 不等价")
    return 0 if ok else 1


# ───────────────────────── main ─────────────────────────
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["list", "synth", "steps", "script", "net", "menu", "corners", "tree", "compare", "equiv", "sram", "memcost", "ports"])
    ap.add_argument("names", nargs="*")
    ap.add_argument("--pdk", default="sky130", choices=sorted(pdks.PDKS))
    ap.add_argument("--corner", default="tt", choices=["tt", "ss", "ff"])
    ap.add_argument("--recipe", default="area", choices=["area", "speed"])
    ap.add_argument("--target", type=int, default=1000)
    ap.add_argument("--only", default="")
    ap.add_argument("--adder", default="", choices=["", *ADDERS])
    ap.add_argument("--set", action="append")
    ap.add_argument("--table", type=Path, help="换一份设计登记表")
    ap.add_argument("--min-mhz", type=float)
    ap.add_argument("--max-area", type=float, help="µm²")
    ap.add_argument("--kib", type=int)
    ap.add_argument("--max-mm2", type=float)
    ap.add_argument("--count", type=int, default=4, help="net：打印几个单元")
    ap.add_argument("--find", default="", help="net：只打印接着这根线的单元，例如 regs[0][5]")
    for f in ("icg", "enflop", "cells", "path", "json", "fresh", "break", "where", "netlist"):
        ap.add_argument(f"--{f}", action="store_true")
    a = ap.parse_args()
    libview.P = pdks.get(a.pdk)

    if a.cmd == "sram":
        ms = srams(libview.P)
        if not ms:
            sys.exit(f"{libview.P['label']}：本机没有 SRAM 硬宏的数据" + ("（它的宏由在线的编译器生成）" if a.pdk == "ics55" else f"；先运行 {libview.P['setup']}"))
        if a.kib:
            b = sram_bank(libview.P, a.kib)
            print(f"{a.kib} KiB（一次读写 32 位）最省的拼法：{b['count']} 块 {b['macro']}，合计 {b['area'] / 1e6:.2f} mm²")
            if a.max_mm2 is None:
                return 0
            ok = b["area"] / 1e6 <= a.max_mm2
            print(f"{'PASS' if ok else 'FAIL'}  上限 {a.max_mm2:g} mm²" + ("" if ok else f"，是上限的 {b['area'] / 1e6 / a.max_mm2:.1f} 倍"))
            return 0 if ok else 1
        if a.json:
            print(json.dumps(ms, ensure_ascii=False))
            return 0
        print(libview.table(["宏", "容量", "端口", "外形 µm", "面积 µm²", "每位 µm²", "读出 ns"],
                            [[m["name"], f"{m['words']} × {m['width']} 位", m["ports"], f"{m['size'][0]:.0f} × {m['size'][1]:.0f}", f"{m['area']:,.0f}", f"{m['per_bit']:.1f}",
                              f"{m['access_ns']:.1f}" if m["access_ns"] else "-"] for m in ms], right={3, 4, 5, 6}, indent=""))
        one = [m for m in ms if m["rw"] == 1]
        fixed, per = sram_fit(one)
        print(f"\n按{'这两个' if len(one) == 2 else f' {len(one)} 个单口的'}宏拟合：面积 ≈ {fixed:,.0f} + {per:.2f} × 位数（µm²）。前一项是译码、读出放大、时序控制这些外围，不管多小都要付")
        return 0

    book = designs(a.table)
    if a.cmd == "list":
        print(libview.table(["名字", "是什么", "顶层模块", "状态"], [[d.name, d.note, d.top, "有" if not d.missing() else "缺 " + d.missing()[0]] for d in book.values()], indent=""))
        return 0
    if a.cmd in ("memcost", "ports"):
        fn, pr = (memcost, print_memcost) if a.cmd == "memcost" else (ports, print_ports)
        rows = fn(book, a)
        print(json.dumps(rows, ensure_ascii=False)) if a.json else pr(rows)
        return 0
    bad = [n for n in a.names if n not in book]
    if bad or not a.names:
        sys.exit(f"没有这个设计：{' '.join(bad)}。有：{' '.join(book)}")

    if a.cmd == "compare":
        rows = []
        for n in a.names:
            try:
                rows.append(Job(book[n], a).run(a.fresh))
            except SystemExit as e:                          # 一个设计综合不过，不耽误其他的
                print(e, file=sys.stderr)
                rows.append({"name": n, "note": book[n].note, "error": str(e)})
        print(json.dumps(rows, ensure_ascii=False)) if a.json else print_compare(rows)
        return 0
    if a.cmd == "menu":
        rows = []
        for only in MENU[a.pdk]:
            a.only = only
            rows.append((only, Job(book[a.names[0]], a).run(a.fresh)))
        print(json.dumps([s | {"only": o} for o, s in rows], ensure_ascii=False)) if a.json else print_menu(rows)
        return 0
    job = Job(book[a.names[0]], a, hier=a.cmd == "tree")
    if a.cmd == "script":
        print_script(job)
        return 0
    s = job.run(a.fresh)
    if s.get("missing"):
        sys.exit(f"{s['name']}：还缺源文件 {' '.join(s['missing'])}")
    if a.where:
        print(s["verilog"])
        return 0
    if a.cmd == "net":
        print_net(s, a.count, a.find)
        return 0
    if a.cmd == "corners":
        r = retime(job, s)
        print(json.dumps(r, ensure_ascii=False)) if a.json else print_corners(job, s, r)
        slow = r.get("ss", {}).get("mhz", 0)
        if a.min_mhz:
            print(f"{'PASS' if slow >= a.min_mhz else 'FAIL'}  最慢的工艺角下 {slow:.0f} MHz，下限 {a.min_mhz:g}")
        return 0 if not a.min_mhz or slow >= a.min_mhz else 1
    if a.cmd == "equiv":
        return equiv(job, s, getattr(a, "break"))
    if a.cmd == "tree":
        flat = Job(book[a.names[0]], a).run(a.fresh)
        s["flat_area"] = flat["area"]
        print(json.dumps(s, ensure_ascii=False)) if a.json else print_tree(s, flat, a)
        return 0
    if a.json:
        print(json.dumps(s, ensure_ascii=False))
    elif a.cmd == "steps":
        print_steps(s, a)
    else:
        print_synth(s, a)
    bad = 0
    for ok, text in ([(s["area"] <= a.max_area, f"面积 {s['area']:,.0f} µm²，上限 {a.max_area:,.0f}")] if a.max_area else []) + \
            ([(s.get("fmax_mhz", 0) >= a.min_mhz, f"估计能跑 {s.get('fmax_mhz', 0):.0f} MHz，下限 {a.min_mhz:g}")] if a.min_mhz else []):
        print(f"{'PASS' if ok else 'FAIL'}  {text}")
        bad += not ok
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
