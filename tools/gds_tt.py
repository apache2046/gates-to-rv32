"""Tiny Tapeout 的项目：新建、测试、做成版图、自己先查一遍、验收。只用标准库。

    python3 tools/gds_tt.py new asic/tiny/ex/mychip --topic music --top tt_um_me_mychip
                                                                 新建一个项目。题目：music spimac vga，或者 counter
    python3 tools/gds_tt.py test asic/tiny/bounce                运行项目自带的 cocotb 测试；后面加 gates 就测做完版图以后的网表
    python3 tools/gds_tt.py mutate asic/tiny/bounce --n 8        往 RTL 里各改坏一处，看测试抓不抓得住
                                                                 --skip 测试名：假装没有写这个测试；--list：只列出要改哪里
    python3 tools/gds_tt.py wav asic/tiny/sol/music              音乐盒：把测试时录下的引脚变化存成 WAV，听一听
    python3 tools/gds_tt.py harden asic/tiny/bounce              照官方的 src/config.json 做成版图（--jobs 4）
    python3 tools/gds_tt.py check asic/tiny/bounce               交出去之前能自己查的：引脚位置、大小、用了哪些层、单元名、info.yaml
    python3 tools/gds_tt.py accept asic/tiny/bounce              验收：上面几样从头到尾做一遍，逐条打勾

check 只是照着官方预检的几项自己写的，不能代替它；提交以后官方的服务器会用自己的流程重做一遍、再查一遍。
不写目录时用 asic/gds/designs/tt（正文里那个计数器）。
"""
from __future__ import annotations

import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import LOCAL, ROOT  # noqa: E402
from gds import BUILD, GDS, native_env  # noqa: E402
from gds_read import cell_bbox, read_def, read_gds  # noqa: E402
from setup_gds import PDK_ROOT  # noqa: E402

TT = GDS / "designs" / "tt"
TILE = TT / "local" / "tt_block_1x1_pg.def"                 # 一格的外形和 43 个引脚的位置，来自官方的 tt-support-tools


class Project:
    """一个项目目录：官方模板的样子，info.yaml、src/、test/、docs/。"""

    def __init__(self, d: Path):
        self.dir = d.resolve()
        if not (self.dir / "info.yaml").exists():
            sys.exit(f"{d} 里没有 info.yaml，不像是一个 Tiny Tapeout 项目")
        self.info = (self.dir / "info.yaml").read_text(encoding="utf-8")
        self.name = self.dir.name
        self.top = self.key("top_module")
        block = self.info[self.info.index("source_files:"):self.info.index("pinout:")]
        self.files = re.findall(r'^\s*- "([^"]+)"', block, re.M)
        self.fin = BUILD / self.name / "run" / "final"

    def key(self, k: str) -> str:
        m = re.search(rf'^\s*{k}:\s*"([^"]*)"', self.info, re.M)
        return m[1] if m else ""

    @property
    def sources(self) -> list[Path]:
        return [self.dir / "src" / f for f in self.files]


# ───────────────────────────────── 新建 ─────────────────────────────────
TINY = ROOT / "asic" / "tiny"
TOPICS = {   # 题目: (说明, 现在里面有什么)
    "music": ("音乐盒和呼吸灯", "一个空壳和一份验收测试，测试现在通不过"),
    "spimac": ("SPI 从机里的乘加器", "一个空壳和一份验收测试，测试现在通不过"),
    "vga": ("VGA 图案", "参考项目 bounce 的一份拷贝，能跑通；把画面换成你自己的"),
    "counter": ("空白项目", "正文里的计数器，能跑通；全部换成你自己的"),
}


def cmd_new(d: Path, top: str, title: str, topic: str) -> int:
    """官方模板的目录，加上题目自带的文件，换掉顶层的名字。"""
    if topic not in TOPICS:
        sys.exit("没有这个题目。可以选：" + "、".join(f"{k}（{v[0]}）" for k, v in TOPICS.items()))
    if top and not re.fullmatch(r"tt_um_[a-z0-9_]+", top):
        sys.exit("顶层模块名要以 tt_um_ 开头，后面只用小写字母、数字和下划线，最好带上你自己的名字，免得和别人重复")
    if d.exists():
        old = d.with_name(f"{d.name}.old{time.strftime('%m%d%H%M%S')}")
        d.rename(old)
        print(f"原来的 {d.name}/ 改名叫 {old.name}/，没有删")
    skip = shutil.ignore_patterns("local", "config.yaml", "sim_build", "__pycache__", "*.fst", "results.xml", "formal", "frame.hex", "edges.txt")
    shutil.copytree(TT, d, ignore=skip)
    if topic != "counter":
        (d / "src" / "counter.sv").unlink()
        shutil.copytree(TINY / "bounce" if topic == "vga" else TINY / "topics" / topic, d, ignore=skip, dirs_exist_ok=True)
        files = Project(d).files
        mk = d / "test" / "Makefile"
        mk.write_text(re.sub(r"^PROJECT_SOURCES = .*$", "PROJECT_SOURCES = " + " ".join(files), mk.read_text(encoding="utf-8"), flags=re.M), encoding="utf-8")
    old = Project(d).top
    for f in ("info.yaml", "src/project.v", "test/tb.v"):
        p = d / f
        s = p.read_text(encoding="utf-8")
        s = s.replace(old, top) if top else s
        p.write_text(re.sub(r'(title:\s*)"[^"]*"', rf'\1"{title}"', s) if title and f == "info.yaml" else s, encoding="utf-8")
    print(f"建好了 {d.name}/：{TOPICS[topic][0]}，{TOPICS[topic][1]}。顶层 {top or old}")
    print("改 src/ 里的代码。新加的文件要同时写进 info.yaml 和 test/Makefile。")
    return 0


# ───────────────────────────────── 测试 ─────────────────────────────────
def run_tests(p: Path, gates: Path | None = None, frames: Path | None = None, first: bool = False, skip: str = "") -> subprocess.CompletedProcess:
    """在一份拷贝里运行 make（官方模板的 test/Makefile），不弄脏项目目录。gates：做完版图以后的网表。
    first：只想知道有没有测试不通过，见到第一个就停，不等其余的跑完。"""
    env = {k: v for k, v in os.environ.items() if k not in ("MAKEFLAGS", "MAKELEVEL")}
    env["PATH"] = os.pathsep.join([str(LOCAL / "oss-cad-suite" / "bin"), str(LOCAL / "oss-cad-suite" / "py3bin"), env.get("PATH", "/usr/bin:/bin")])
    env |= {"PYTHONDONTWRITEBYTECODE": "1", "COCOTB_ANSI_OUTPUT": "0", "PDK_ROOT": str(PDK_ROOT)}
    if frames:
        env["FRAMES"] = str(frames)
    if skip:
        env["SKIP"] = skip
    cmd = ["make"]
    if gates:
        shutil.copyfile(gates, p / "test" / "gate_level_netlist.v")
        cmd.append("GATES=yes")
        env["GATES"] = "yes"
    if not first:
        return subprocess.run(cmd, cwd=p / "test", env=env, capture_output=True, text=True)
    q = subprocess.Popen(cmd, cwd=p / "test", env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    out = []
    for line in q.stdout:
        out.append(line)
        if re.search(r"cocotb\.regression\s+\S+ failed", line):
            os.killpg(q.pid, signal.SIGKILL)
            break
    q.wait()
    return subprocess.CompletedProcess(cmd, q.returncode, "".join(out), "")


def scratch(pj: Project, name: str) -> Path:
    """项目的一份拷贝，放在 build/ 里。"""
    d = BUILD / pj.name / "test" / name
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(pj.dir, d, ignore=shutil.ignore_patterns("sim_build", "__pycache__", "frames", "*.fst", "results.xml", ".github", "formal"))
    return d


def verdict(r: subprocess.CompletedProcess) -> tuple[int, int]:
    """从 cocotb 的总结里数出通过和没通过的个数。编译都没过时是 (0, 0)。"""
    m = re.search(r"TESTS=(\d+) PASS=(\d+) FAIL=(\d+)", r.stdout)
    return (int(m[2]), int(m[3])) if m else (0, 0)


def cmd_test(pj: Project, gates: bool, quiet: bool = False) -> bool:
    nl = None
    if gates:
        nl = next((pj.fin / "pnl").glob("*.pnl.v"), None)
        if nl is None:
            sys.exit("还没有做成版图：先运行 harden")
    t0 = time.time()
    frames = BUILD / pj.name / "frames"
    r = run_tests(scratch(pj, "gl" if gates else "rtl"), nl, frames)
    ok, bad = verdict(r)
    good = r.returncode == 0 and bad == 0 and ok > 0
    if not quiet:
        for x in re.findall(r"^\s*[\d.]+ns (?:INFO|WARNING)\s+(?:cocotb\.tb|cocotb\.regression)\s+(.*(?:正确|passed|failed).*)$", r.stdout, re.M):
            print("  " + x.strip())
        for x in re.findall(r"^\s*(?:AssertionError|[A-Za-z]+Error): .*$", r.stdout, re.M)[:4]:
            print("  " + x.strip())
        if not ok and not bad:
            print((r.stdout + r.stderr)[-1500:])
        print(f"{'PASS' if good else 'FAIL'}  {pj.name}：{'门级网表' if gates else 'RTL'}，{ok} 个测试通过，{bad} 个没通过，{time.time() - t0:.0f} s")
    return good


def cmd_wav(pj: Project, hz: int = 100_000, rate: int = 44_100) -> int:
    """引脚只有 0 和 1。每个采样点取这一小段时间里的平均值，再去掉直流（板子上的隔直电容做的事），就是喇叭听到的。"""
    src = BUILD / pj.name / "frames" / "tune.txt"
    if not src.exists():
        sys.exit("还没有录音：先运行一遍 test")
    ev = [(int(a), int(b)) for a, b, _ in (x.split() for x in src.read_text().splitlines())]
    total, out, k, dc = ev[-1][0], bytearray(), 0, 0.0
    step = hz / rate
    for i in range(int(total / step)):
        a, b, high = i * step, (i + 1) * step, 0.0
        while k + 1 < len(ev) and ev[k + 1][0] <= a:
            k += 1
        j, at = k, a
        while at < b:
            end = min(b, ev[j + 1][0]) if j + 1 < len(ev) else b
            high += (end - at) * ev[j][1]
            at, j = end, j + 1
        v = high / step
        dc += (v - dc) * 0.002
        out += int(max(-1, min(1, v - dc)) * 9000).to_bytes(2, "little", signed=True)
    path = BUILD / pj.name / "tune.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(out))
    print(f"{total / hz:.2f} 秒，{len(ev)} 次变化 → {os.path.relpath(path)}")
    return 0


# ───────────────────────────────── 故意改坏 ─────────────────────────────────
SWAPS = [(r"==", "!="), (r"!=", "=="), (r"&&", "||"), (r"\|\|", "&&"), (r"<(?![=<])", ">"), (r">(?![=>])", "<"), (r"(?<=[\w)\]] )\+(?= )", "-"), (r"(?<=[\w)\]] )-(?= )", "+"),
         (r"(?<= )\^(?= )", "|"), (r"(?<= )&(?= )", "|"), (r"1'b0", "1'b1"), (r"1'b1", "1'b0")]


def mutants(pj: Project, n: int, seed: int) -> list[tuple[str, int, str, str]]:
    """在源文件里挑 n 处，各改一个运算符或常数：(文件, 行号, 原来的行, 改坏的行)。注释、参数的声明和 project.v 不动。"""
    sites = []
    for f in pj.sources:
        if f.name == "project.v":
            continue
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            code = line.split("//")[0]
            if re.match(r"\s*(module|input|output|localparam|parameter|endmodule|\))", code):
                continue
            for a, b in SWAPS:
                for m in re.finditer(a, code):
                    if a.startswith("<") and code[m.end():m.end() + 1] == "=":
                        continue
                    sites.append((f.name, i, line, line[:m.start()] + b + line[m.end():]))
            for m in re.finditer(r"(\d+)'d(\d+)", code):
                v = (int(m[2]) + 1) % (1 << int(m[1]))
                sites.append((f.name, i, line, line[:m.start()] + f"{m[1]}'d{v}" + line[m.end():]))
    random.Random(seed).shuffle(sites)
    return sites[:n]


def around(old: str, new: str, wide: int = 13) -> str:
    """只留改动的地方和它左右的一小段：…原来 → 改成…"""
    i = next(k for k in range(len(new)) if old[k:k + 1] != new[k])
    j = 0
    while j < min(len(old), len(new)) - i and old[-1 - j] == new[-1 - j]:
        j += 1
    a, b = max(0, i - wide), min(len(old), len(old) - j + wide)
    cut = lambda s, e: ("…" if a and old[:a].strip() else "") + s[a:e].strip() + ("…" if e < len(s) else "")       # noqa: E731
    return f"{cut(old, b)}  →  {cut(new, b + len(new) - len(old))}"


def cmd_mutate(pj: Project, n: int, seed: int, jobs: int, skip: str = "", only_list: bool = False) -> float:
    """每个改坏的版本跑一遍 RTL 测试；测试没有发现的，把那一行打印出来。"""
    ms = mutants(pj, n, seed)
    if only_list:
        for f, i, old, new in ms:
            print(f"  {f}:{i:<4}{around(old, new)}")
        return 1.0

    def one(k: int) -> tuple[bool, str]:
        f, i, _, new = ms[k]
        d = scratch(pj, f"mut{k}")
        t = (d / "src" / f).read_text(encoding="utf-8").splitlines()
        t[i - 1] = new
        (d / "src" / f).write_text("\n".join(t) + "\n", encoding="utf-8")
        r = run_tests(d, first=True, skip=skip)
        shutil.rmtree(d, ignore_errors=True)
        return r.returncode != 0 or verdict(r)[1] > 0, "" if "cocotb.regression" in r.stdout else "编译不过"
    with ThreadPoolExecutor(jobs) as ex:
        res = list(ex.map(one, range(len(ms))))
    for (f, i, old, new), (hit, why) in zip(ms, res):
        print(f"  {'抓住  ' if hit else '★ 漏掉'}  {f}:{i:<4}{around(old, new)}" + (f"（{why}）" if why else ""))
    got = sum(h for h, _ in res)
    print(f"改坏了 {len(res)} 处，测试抓住 {got} 处" if res else "除了 project.v 没有别的源文件，没有地方可以改坏")
    return got / max(1, len(res))


# ───────────────────────────────── 做成版图 ─────────────────────────────────
def cmd_harden(pj: Project, rest: list[str]) -> int:
    """官方的服务器从 info.yaml 自动生成几项设置，再和 src/config.json 合在一起。这里照它的 librelane_user_config() 做同样的事。"""
    if pj.key("tiles") != "1x1":
        sys.exit("这个脚本只带了一格（1x1）的模板；更大的要到官方的 tt-support-tools 里取相应的 DEF")
    cfg = BUILD / pj.name / "user_config.yaml"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    die = read_def(TILE)
    cfg.write_text(f"""# 由 tools/gds_tt.py 从 info.yaml 生成
meta:
  version: 3
  flow: Classic
DESIGN_NAME: {pj.top}
VERILOG_FILES: [{', '.join(f'dir::src/{f}' for f in pj.files)}]
DIE_AREA: [0, 0, {die.um(die.die[2]):.2f}, {die.um(die.die[3]):.2f}]
FP_DEF_TEMPLATE: {TILE}
VDD_PIN: VPWR
GND_PIN: VGND
RT_MAX_LAYER: met4
""", encoding="utf-8")
    return subprocess.run([sys.executable, "-B", str(ROOT / "tools" / "gds.py"), "run", str(pj.dir), "--cfg", str(cfg), "--extra", str(pj.dir / "src" / "config.json"), *rest]).returncode


# ───────────────────────────────── 查 ─────────────────────────────────
def cmd_check(pj: Project, gds: Path | None = None, de: Path | None = None, paper: bool = True) -> int:
    bad = 0

    def say(ok: bool, what: str, detail: str = "") -> None:
        nonlocal bad
        bad += not ok
        print(f"  {'通过' if ok else '★ 不对'}  {what}" + (f"：{detail}" if detail else ""))
    if paper:
        src = "\n".join(f.read_text(encoding="utf-8") for f in pj.sources if f.exists())
        say(pj.top.startswith("tt_um_") and re.search(rf"\bmodule {pj.top}\b", src) is not None, "顶层模块名以 tt_um_ 开头，和 info.yaml 一致", pj.top)
        say(all(f.exists() for f in pj.sources), "info.yaml 里列的源文件都在", "、".join(pj.files))
        mk = (pj.dir / "test" / "Makefile").read_text(encoding="utf-8")
        listed = re.search(r"^PROJECT_SOURCES\s*=\s*(.*)$", mk, re.M)
        say(listed is not None and sorted(listed[1].split()) == sorted(pj.files), "test/Makefile 里的源文件和 info.yaml 一样")
        empty = [k for k in ("title", "author", "description") if not pj.key(k)]
        say(not empty, "标题、作者、说明都填了", "还空着：" + "、".join(empty) if empty else "")
        doc = (pj.dir / "docs" / "info.md").read_text(encoding="utf-8")
        say("## How it works" in doc and "Explain how" not in doc, "docs/info.md 写好了")
    if de is None and not (pj.fin / "def" / f"{pj.top}.def").exists():
        print("  还没有版图，跳过和版图有关的几项：先运行 make harden")
        return bad
    want, got = read_def(TILE), read_def(de or pj.fin / "def" / f"{pj.top}.def")
    size = lambda d: tuple(round(d.um(z), 3) for z in d.die[2:])                    # noqa: E731
    say(size(want) == size(got), "一格的大小", "{} × {} µm".format(*size(got)))
    um = lambda d, p: sorted((ly, *(round(d.um(z), 3) for z in xy)) for ly, *xy in p["rects"])       # noqa: E731
    off = [n for n, p in want.ports.items() if n not in got.ports or um(got, got.ports[n]) != um(want, p)]
    say(not off, f"{len(want.ports)} 个信号引脚的层、位置、大小都和模板一样", "不一样的：" + "、".join(off[:5]) if off else "")
    g = read_gds(gds or pj.fin / "gds" / f"{pj.top}.gds")
    met5 = sum((ly, dt) == (72, 20) for c in g.cells.values() for ly, dt, _ in c.polys)
    say(met5 == 0, "没有用第 5 层金属", f"有 {met5} 个图形" if met5 else "")
    names = [n for n in g.cells if re.search(r"[^A-Za-z0-9_$-]", n)]
    say(not names, "单元名只用了字母、数字、_、$、-", "、".join(names[:5]))
    t = g.tops()[0]
    die = (0, 0, *size(want))
    edge = [tuple(round(z * g.dbu, 3) for z in (min(p[0] for p in q), min(p[1] for p in q), max(p[0] for p in q), max(p[1] for p in q)))
            for ly, dt, q in g.cells[t].polys if (ly, dt) == (235, 4)]
    say(die in edge, "有一个和一格同样大的边界框（235/4 层）", "" if die in edge else f"实际是 {edge or '没有'}")
    box = tuple(round(z * g.dbu, 3) for z in cell_bbox(g, t))
    say(box == die, "没有图形伸到边界外面", "" if box == die else f"图形占到 {box}")
    return bad


# ───────────────────────────────── 验收 ─────────────────────────────────
def fresh(pj: Project) -> bool:
    """版图是不是用现在这份源文件做的。"""
    m = pj.fin / "metrics.json"
    return m.exists() and all(f.stat().st_mtime < m.stat().st_mtime for f in [*pj.sources, pj.dir / "src" / "config.json", pj.dir / "info.yaml"])


def cmd_accept(pj: Project, n: int, seed: int, jobs: int) -> int:
    """验收：一条一条做，最后给一张表。做版图最花时间，源文件没有变过就用上次的。"""
    res: list[tuple[str, bool, str]] = []

    def item(what: str, ok: bool, detail: str = "") -> None:
        res.append((what, ok, detail))
        print(f"── {what}：{'通过' if ok else '★ 没有通过'}" + (f"（{detail}）" if detail else ""), flush=True)
    v = subprocess.run([str(LOCAL / "oss-cad-suite" / "bin" / "verilator"), "--lint-only", "-Wall", "--top-module", pj.top, *map(str, pj.sources)], env=native_env(1), capture_output=True, text=True)
    warn = len(re.findall(r"^%(?:Warning|Error)-?\w*:", v.stdout + v.stderr, re.M))
    item("静态检查没有警告", v.returncode == 0 and warn == 0, f"{warn} 条" if warn else "")
    item("RTL 测试全部通过", cmd_test(pj, False))
    if not res[-1][1]:
        print(f"FAIL  {pj.name}：先让 RTL 测试全部通过，再往下走。做版图很花时间，不值得给错的设计做")
        return 1
    rate = cmd_mutate(pj, n, seed, jobs)
    item(f"测试抓得住错误：改坏 {n} 处，至少抓住八成", rate >= 0.8, f"抓住 {rate * 100:.0f}%")
    old = fresh(pj)
    item("做成版图", old or cmd_harden(pj, ["--jobs", str(jobs)]) == 0, "源文件没有变过，用上次做的" if old else "")
    if not (pj.fin / "metrics.json").exists():
        print("没有版图，后面几条查不了")
        return 1
    m = json.loads((pj.fin / "metrics.json").read_text())
    f = lambda k: float(m.get(k) or 0)                                             # noqa: E731
    item("DRC、LVS、天线都是 0", all(f(k) == 0 for k in ("magic__drc_error__count", "design__lvs_error__count", "antenna__violating__nets", "route__drc_errors")))
    item("九个 corner 的 setup 和 hold 都满足", f("timing__setup_vio__count") == 0 and f("timing__hold_vio__count") == 0,
         f"最差的 slack：setup {f('timing__setup__ws'):+.2f} ns，hold {f('timing__hold__ws'):+.3f} ns")
    item("放得进一格，还留有余地", f("design__instance__utilization") <= 0.85, f"用了 {f('design__instance__utilization') * 100:.0f}%")
    item("引脚、大小、层、文件和说明", cmd_check(pj) == 0)
    eq = subprocess.run([sys.executable, "-B", str(ROOT / "tools" / "gds_equiv.py"), str(pj.dir)], capture_output=True, text=True)
    print("\n".join("  " + x for x in (eq.stdout + eq.stderr).splitlines()[-6:]))
    item("证明最后的网表和 RTL 等价", eq.returncode == 0)
    item("门级网表的测试也全部通过", cmd_test(pj, True))
    bad = [w for w, ok, _ in res if not ok]
    if "yourname" in pj.top:
        print("提醒：顶层模块名里还是 yourname，提交之前换成你自己的（info.yaml、src/project.v、test/tb.v 三处）")
    print(f"{'PASS' if not bad else 'FAIL'}  {pj.name}：{len(res)} 条里通过 {len(res) - len(bad)} 条" + (("；没通过的：" + "、".join(bad)) if bad else ""))
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("new", "test", "wav", "mutate", "harden", "check", "accept"):
        print(__doc__)
        return 0 if not argv or argv[0] in ("-h", "--help") else 2
    what, rest = argv[0], argv[1:]
    opt = {"--top": "", "--title": "", "--topic": "counter", "--n": "10", "--seed": "1", "--jobs": "4", "--skip": ""}
    pos, i = [], 0
    while i < len(rest):
        if rest[i] in opt:
            opt[rest[i]] = rest[i + 1]
            i += 2
        else:
            pos.append(rest[i])
            i += 1
    if what == "new":
        if not pos:
            sys.exit("用法：python3 tools/gds_tt.py new 目录 --topic music --top tt_um_你的名字_项目名")
        return cmd_new(Path(pos[0]), opt["--top"], opt["--title"], opt["--topic"])
    named = [x for x in pos if x not in ("gates", "--list") and not x.endswith((".gds", ".def"))]
    d = next((p for x in named for p in (Path(x), ROOT / x) if (p / "info.yaml").exists()), None)
    if named and d is None:
        sys.exit(f"没有这个项目：{named[0]}（里面要有 info.yaml）")
    pj = Project(d or TT)
    if what == "test":
        return 0 if cmd_test(pj, "gates" in pos) else 1
    if what == "wav":
        return cmd_wav(pj)
    if what == "mutate":
        return 0 if cmd_mutate(pj, int(opt["--n"]), int(opt["--seed"]), int(opt["--jobs"]), opt["--skip"], "--list" in pos) >= 0.8 else 1
    if what == "harden":
        return cmd_harden(pj, ["--jobs", opt["--jobs"]])
    if what == "check":
        other = [Path(x) for x in pos if x.endswith((".gds", ".def"))]             # 换一份版图来查：应当查得出不对
        bad = cmd_check(pj, *other)
        shell = next((t for t in ("music", "spimac") if (TINY / "topics" / t / "src" / "project.v").read_bytes() == (pj.dir / "src" / "project.v").read_bytes()), None)
        if shell:
            print("  src/ 里还是原来的空壳，没有什么可以仿真的。改查三份参考设计，它们的 RTL 测试应当全部通过：")
            for x in ("sol/music", "sol/spimac", "bounce"):
                ok = cmd_test(Project(TINY / x), False, quiet=True)
                bad += not ok
                print(f"  {'通过' if ok else '★ 不对'}  {x}", flush=True)
        print(f"{'FAIL' if bad else 'PASS'}  {pj.name}：" + (f"{bad} 项不对" if bad else "能查的都对"))
        return 1 if bad else 0
    return cmd_accept(pj, int(opt["--n"]), int(opt["--seed"]), int(opt["--jobs"]))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
