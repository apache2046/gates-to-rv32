"""把一个设计从 RTL 跑到版图：替你把 LibreLane 需要的环境、路径、版本都摆好。只用标准库。

    python3 tools/gds.py run counter                         跑完整的流程；设计在 asic/gds/designs/counter/，也可以写别处的目录
    python3 tools/gds.py run rv32 --tag try2 -c CLOCK_PERIOD=22    换一个名字另存一份，临时改几个变量
    python3 tools/gds.py run rv32 --to OpenROAD.Floorplan    只跑到这一步；run rv32 --from next 再从停下的地方接着跑
    python3 tools/gds.py run rv32 --tag first --cfg first.yaml   用设计目录里的另一份配置，代替 config.yaml
    python3 tools/gds.py steps                               流程一共有哪些步骤（--from、--to 用的就是这些名字）
    python3 tools/gds.py steps counter                       这次运行里每一步花了多久
    python3 tools/gds.py versions                            工具和工艺库的版本
    python3 tools/gds.py tool openroad …                     在同样的环境里直接运行某个工具

结果在 asic/gds/build/<设计>/<名字>/：每一步一个带编号的目录（里面有它的命令、日志、报告），final/ 里是最后的版图。
屏幕上只打印每一步的名字和用时，完整输出另存在 asic/gds/build/<设计>/<名字>.log。

运行环境（--runtime）：native  tools/setup_gds.py 装的 Python 轮子（默认；教程里所有的结果都是它跑出来的）
                       docker / podman / container   LibreLane 的容器镜像，没有轮子的平台才需要；这条路没有实测过
占用的核数：--jobs，默认 4。
"""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import LOCAL, ROOT  # noqa: E402
from setup_gds import HOME, IMAGE, LIBRELANE, PDK, PDK_HASH, PDK_ROOT, VENV  # noqa: E402

GDS = ROOT / "asic" / "gds"
BUILD = GDS / "build"


def klayout_bin() -> str:
    """完整的 KLayout 程序（跑 Ruby 写的 DRC 规则要用）；没有就返回空串。"""
    app = HOME / "klayout.app" / "Contents" / "MacOS" / "klayout"
    return str(app) if app.exists() else (shutil.which("klayout") or "")


def native_env(jobs: int) -> dict[str, str]:
    """虚拟环境里的工具排在最前面，Verilator、Icarus 用 OSS CAD Suite 的。主目录换成一个空的，免得读到你自己的 .magicrc 之类。"""
    env = {k: v for k, v in os.environ.items() if k.lower() not in ("http_proxy", "https_proxy", "all_proxy", "pythonpath", "pythonhome")}
    home = HOME / "home"
    home.mkdir(parents=True, exist_ok=True)
    env["PATH"] = os.pathsep.join([str(VENV / "bin"), str(LOCAL / "oss-cad-suite" / "bin"), "/usr/bin", "/bin", "/usr/sbin", "/sbin"])
    env |= {"HOME": str(home), "PYTHONDONTWRITEBYTECODE": "1", "_OPENLANE_MAX_CORES": str(jobs), "COLUMNS": "200",
            "LC_ALL": "en_US.UTF-8" if platform.system() == "Darwin" else "C.UTF-8", "TERM": "dumb"}
    if klayout_bin():
        env["__LLN_OVERRIDE_KLAYOUT"] = klayout_bin()
    return env


class Runtime:
    """在本机或者容器里运行一条命令。容器里课程目录挂在 /work，工艺库挂在 /pdk。"""

    def __init__(self, kind: str, jobs: int, mem: str = "16G"):
        self.kind, self.jobs, self.mem = kind, jobs, mem

    def path(self, p: Path) -> str:
        return str(p) if self.kind == "native" else "/work/" + str(p.relative_to(ROOT))

    @property
    def pdk_root(self) -> str:
        return str(PDK_ROOT) if self.kind == "native" else "/pdk"

    def command(self, cmd: list[str], cwd: Path) -> tuple[list[str], dict]:
        if self.kind == "native":
            return cmd, {"cwd": cwd, "env": native_env(self.jobs)}
        limit = ["--cpus", str(self.jobs), "--memory", self.mem]
        user = ["--user", f"{os.getuid()}:{os.getgid()}"] if self.kind == "docker" and platform.system() == "Linux" else []
        return ([self.kind, "run", "--rm", *limit, *user, "-v", f"{ROOT}:/work", "-v", f"{PDK_ROOT}:/pdk", "-w", self.path(cwd),
                 "-e", "HOME=/tmp", "-e", f"_OPENLANE_MAX_CORES={self.jobs}", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "COLUMNS=200", IMAGE, *cmd], {})

    def run(self, cmd: list[str], cwd: Path = GDS, **kw) -> subprocess.CompletedProcess:
        c, extra = self.command(cmd, cwd)
        return subprocess.run(c, **extra, **kw)

    def popen(self, cmd: list[str], cwd: Path = GDS, **kw) -> subprocess.Popen:
        c, extra = self.command(cmd, cwd)
        return subprocess.Popen(c, **extra, **kw)


def pick_runtime(want: str, jobs: int) -> Runtime:
    """默认只用本机的工具。容器要自己点名（--runtime docker），绝不自动启动。"""
    if want in ("docker", "podman", "container"):
        return Runtime(want, jobs)
    if (VENV / "bin" / "librelane").exists():
        return Runtime("native", jobs)
    sys.exit("还没有装好工具。先在课程根目录运行：python3 tools/setup_gds.py")


def hms(s: float) -> str:
    return f"{s:.1f} s" if s < 60 else f"{int(s // 60)} 分 {int(s % 60):02d} 秒"


# ───────────────────────────────── 命令 ─────────────────────────────────
def cmd_versions(rt: Runtime) -> int:
    code = ("import importlib.metadata as m, klayout.db as k; from pyosys import libyosys as y; "
            "print('LibreLane', m.version('librelane')); print(y.Globals.yosys_version_str); print('KLayout（模块）', k.__version__)")
    print(f"运行环境：{rt.kind}" + ("" if rt.kind == "native" else f"（{IMAGE}）") + f"，{platform.system()} {platform.machine()}")
    py = str(VENV / "bin" / "python") if rt.kind == "native" else "python3"
    for cmd, label in (([py, "-B", "-c", code], ""), (["openroad", "-version"], "OpenROAD "), (["sta", "-version"], "OpenSTA "), (["magic", "--version"], "Magic "),
                       (["netgen", "-noconsole", "-batch", "quit"], ""), (["verilator", "--version"], "")):
        if rt.kind == "native" and cmd[0] in ("openroad", "sta", "magic", "netgen"):
            cmd[0] = str(VENV / "bin" / cmd[0])
        r = rt.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        for line in r.stdout.decode("utf-8", "replace").splitlines():
            if line.strip() and "Warning" not in line:
                print(label + line.strip())
    k = klayout_bin()
    print(f"KLayout（程序）{'有：' + os.path.relpath(k, ROOT) if k.startswith(str(ROOT)) else '有' if k else '没有装，跳过它的 DRC（python3 tools/setup_gds.py --klayout）'}")
    print(f"工艺库 {PDK}，open_pdks {PDK_HASH[:12]}")
    return 0


def step_dirs(run: Path) -> list[Path]:
    return sorted((p for p in run.iterdir() if p.is_dir() and re.match(r"\d+-", p.name)), key=lambda p: int(p.name.split("-")[0])) if run.exists() else []


def step_id(d: Path) -> str:
    try:
        return json.loads((d / "config.json").read_text())["meta"]["step"]
    except (OSError, KeyError, ValueError):
        return d.name.split("-", 1)[1]


def runtime_s(d: Path) -> float:
    m = re.match(r"(\d+):(\d+):([\d.]+)", (d / "runtime.txt").read_text()) if (d / "runtime.txt").exists() else None
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0


def cmd_steps(run: Path) -> int:
    ds = step_dirs(run)
    if not ds:
        sys.exit(f"{run.relative_to(ROOT)} 里还没有运行过的步骤：先运行 make gds D={run.parent.name}")
    tot = sum(runtime_s(d) for d in ds)
    print(f"{run.relative_to(ROOT)}：{len(ds)} 步，合计 {hms(tot)}")
    for d in ds:
        t = runtime_s(d)
        print(f"  {d.name.split('-')[0]:>3}  {step_id(d):<36} {t:8.1f} s  {'█' * round(40 * t / tot) if tot else ''}")
    return 0


def flow_steps(rt: Runtime) -> list[str]:
    """Classic 流程的全部步骤，按先后排。同一种步骤做好几遍时，后面的带 -1、-2。"""
    code = "from librelane.flows import Flow; print(*(s.id for s in Flow.factory.get('Classic').Steps))"
    py = [str(VENV / "bin" / "python"), "-B"] if rt.kind == "native" else ["python3"]
    r = rt.run([*py, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode:
        sys.exit("问不出流程的步骤：\n" + r.stderr.decode("utf-8", "replace")[-1500:])
    return r.stdout.decode().split()


def next_step(rt: Runtime, run: Path) -> str:
    """上次停在哪：最后一步做完了就是它的下一步，没做完就是它自己。

    把已经做完的一步再写给 --from，它会在自己的结果上再做一遍：电源网格叠着电源网格，当场出错；别的步骤可能不出声。"""
    ds = step_dirs(run)
    ids = flow_steps(rt)
    if not ds:
        sys.exit(f"{run.relative_to(ROOT)} 里还没有做完的步骤，没有地方可以接着跑")
    slug = [s.lower().replace(".", "-") for s in ids]
    k = slug.index(ds[-1].name.split("-", 1)[1])
    k += (ds[-1] / "state_out.json").exists()
    if k == len(ids):
        sys.exit("已经跑到头了")
    return ids[k]


def cli_value(c: str) -> str:
    """命令行上的列表：LibreLane 要的是 a,b,c；照配置文件里的样子写成 ["a","b","c"] 它会把括号和引号当成名字的一部分。这里两种都收。"""
    k, _, v = c.partition("=")
    if v.startswith("["):
        v = ",".join(str(x) for x in json.loads(v)) + ","       # 结尾留一个逗号：只有一项时也认得出是列表
    return f"{k}={v}"


def errors(text: str) -> list[str]:
    """从日志里摘出错误：[E] 开头的一行，和它后面缩进的续行。每行右边的“源文件:行号”去掉。"""
    out, on = [], False
    for t in text.splitlines():
        if re.match(r"\[[\d:]+\] \[", t):
            on = "] [E] " in t[:20]
        if on:
            out.append(re.sub(r"\s{3,}\S+\.py:\d+$", "", t.rstrip()))
    return [x.replace(str(ROOT) + "/", "") for x in out if x.strip()]


def design_dir(design: str) -> Path:
    """designs/ 里的一个名字，或者别处的一个目录。"""
    for d in (GDS / "designs" / design, Path(design), ROOT / design):
        if d.is_dir():
            return d.resolve()
    sys.exit(f"没有这个设计：{design}。designs/ 里有：" + "、".join(sorted(p.name for p in (GDS / "designs").iterdir() if p.is_dir())))


def cmd_run(rt: Runtime, design: str, a: dict) -> int:
    ddir = design_dir(design)
    design = ddir.name
    if sram_missing(design):
        print(NO_SRAM)
        return 0
    cfgs = [p for p in ([ddir / a["cfg"]] if a["cfg"] else [ddir / "config.yaml", ddir / "config.json"]) if p.exists()]
    if not cfgs:
        sys.exit(f"没有找到 {ddir.relative_to(ROOT)}/{a['cfg'] or 'config.yaml'}")
    run = BUILD / design / a["tag"]
    log = BUILD / design / (a["tag"] + ".log")
    if run.exists() and not a["from"]:
        shutil.rmtree(run)
    run.mkdir(parents=True, exist_ok=True)
    if a["from"] == "next":
        a["from"] = next_step(rt, run)
        print("接着跑：从", a["from"], "开始")
    over = list(a["config"])
    if rt.kind == "native" and not klayout_bin() and not any(c.startswith("RUN_KLAYOUT_DRC=") for c in over):
        over.append("RUN_KLAYOUT_DRC=false")
        print("没有装 KLayout 程序，跳过它的那套 DRC（Magic 的 DRC 照常）。要装：python3 tools/setup_gds.py --klayout")
    py = [str(VENV / "bin" / "python"), "-B"] if rt.kind == "native" else ["python3"]
    cmd = [*py, "-m", "librelane", "--condensed", "--manual-pdk", "--pdk-root", rt.pdk_root, "--pdk", PDK, "--design-dir", rt.path(ddir),
           "--force-run-dir", rt.path(run), "-j", str(rt.jobs)]
    for c in over:
        cmd += ["-c", cli_value(c)]
    for k in ("from", "to"):
        if a[k]:
            cmd += [f"--{k}", a[k]]
    for s in a["skip"]:
        cmd += ["--skip", s]
    cmd += [rt.path(c) for c in cfgs] + [rt.path(Path(x).resolve()) for x in a["extra"]]
    print(f"LibreLane {LIBRELANE}（{rt.kind}），工艺库 {PDK} {PDK_HASH[:8]}，设计 {design} → {run.relative_to(ROOT)}/", flush=True)
    t0 = time.time()
    seen = {d.name for d in step_dirs(run)}              # 接着跑的时候，做过的就不再打印
    last: tuple[str, float] | None = None
    with open(log, "wb") as f:
        p = rt.popen(cmd, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        while True:                                  # 每出现一个新的步骤目录就打印一行
            rc = p.poll()
            for d in step_dirs(run):
                if d.name not in seen:
                    seen.add(d.name)
                    if last:
                        print(f"  {last[0]:<44}{time.time() - last[1]:7.1f} s", flush=True)
                    last = (f"{d.name.split('-')[0]:>3}  {d.name.split('-', 1)[1]}", time.time())
            if rc is not None:
                break
            time.sleep(0.2)
    if last:
        print(f"  {last[0]:<44}{time.time() - last[1]:7.1f} s", flush=True)
    text = re.sub(r"\x1b\[[0-9;]*m", "", log.read_text(encoding="utf-8", errors="replace"))
    log.write_text(text, encoding="utf-8")
    print(f"用时 {hms(time.time() - t0)}，退出码 {rc}；完整输出 {log.relative_to(ROOT)}")
    for t in errors(text)[-24:]:
        print("  | " + t[:190])
    return rc


def finished(design: str, tag: str = "run") -> bool:
    """版图做完了没有：线的电阻电容提取过，后面的报告才有得看。"""
    return any((BUILD / design / tag / "final" / "spef").glob("*/*.spef"))


NO_SRAM = "还没有 SRAM 宏，跳过：先运行 python3 tools/setup_gds.py --sram"


def sram_missing(design: str) -> bool:
    """设计里用了 PDK 的 SRAM 宏，可是宏还没有下载。它有 29 MB，不在默认安装里。"""
    c = GDS / "designs" / design / "config.yaml"
    return c.is_file() and "sky130_sram_macros" in c.read_text(encoding="utf-8") and not (PDK_ROOT / PDK / "libs.ref" / "sky130_sram_macros").is_dir()


def need_sram(design: str) -> None:
    """要用的 SRAM 宏还没有下载：说一句就停。这不算出错，别的命令照样能用。"""
    if sram_missing(design):
        print(NO_SRAM)
        sys.exit(0)


def no_file(path: str) -> None:
    """要读的版图文件不在：看它是哪个设计的，说一句该先做什么，然后停。"""
    p = Path(path).resolve()
    if not p.is_relative_to(BUILD.resolve()):
        sys.exit(f"没有这个文件：{path}")
    design = p.relative_to(BUILD.resolve()).parts[0]
    need_sram(design)
    sys.exit(f"{design} 还没有跑完的版图：先运行 make gds D={design}")


def need_final(design: str, tag: str = "run") -> None:
    """没有做完的版图，就说一句该做什么，不要打印一长串出错信息。"""
    need_sram(design)
    if not finished(design, tag):
        tiny = next((d for d in ("ex/mychip", "bounce", "sol/music", "sol/spimac") if Path(d).name == design), None)
        how = f"在 asic/tiny/ 里运行 make harden P={tiny}" if tiny else f"运行 make gds D={design}" + (f" TAG={tag}" if tag != "run" else "")
        sys.exit(f"{design} 还没有跑完的版图" + (f"（{tag}）" if tag != "run" else "") + f"：先{how}")


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    a: dict = {"tag": "run", "cfg": "", "from": "", "to": "", "config": [], "skip": [], "extra": [], "runtime": os.environ.get("GDS_RUNTIME", ""), "jobs": 4}
    if argv[0] == "tool":
        rt = pick_runtime(a["runtime"], a["jobs"])
        cmd = argv[1:]
        if rt.kind == "native" and (VENV / "bin" / cmd[0]).exists():
            cmd[0] = str(VENV / "bin" / cmd[0])
        return rt.run(cmd, cwd=Path.cwd() if rt.kind == "native" else GDS).returncode
    rest, i = [], 0
    while i < len(argv):
        t = argv[i]
        if t in ("-c", "--config"):
            a["config"].append(argv[i + 1])
            i += 2
        elif t in ("--skip", "--extra"):
            a[t[2:]].append(argv[i + 1])
            i += 2
        elif t.startswith("--") and t[2:] in a:
            a[t[2:]] = int(argv[i + 1]) if t == "--jobs" else argv[i + 1]
            i += 2
        else:
            rest.append(t)
            i += 1
    what = rest[0]
    if what == "steps" and len(rest) > 1:
        need_sram(rest[1])
        return cmd_steps(BUILD / rest[1] / a["tag"])
    if what == "run" and len(rest) < 2:
        design_dir("（没有写）")
    rt = pick_runtime(a["runtime"], a["jobs"])
    if what == "steps":
        for k, s in enumerate(flow_steps(rt), 1):
            print(f"  {k:>3}  {s}")
        return 0
    if what == "versions":
        return cmd_versions(rt)
    if what == "run":
        return cmd_run(rt, rest[1], a)
    print("不认识的命令：", what)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
