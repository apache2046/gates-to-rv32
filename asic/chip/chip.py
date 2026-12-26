"""整颗芯片：把 LibreLane 的 Chip 流程、IHP 的工艺库和这个目录里的脚本接在一起。只用标准库。

    python3 chip.py run hello                      从 RTL 跑到能送去做的 GDS
    python3 chip.py run hello --to OpenROAD.PadRing     只跑到这一步；run hello --from next 再接着跑
    python3 chip.py run hello --from OpenROAD.CTS   退回去，从这一步重做（后面做过的都作废）
    python3 chip.py run hello --tag try2 -c PL_TARGET_DENSITY_PCT=40   换个名字另存一份，临时改几个变量
    python3 chip.py report hello                   成绩单：多大、多快，每项检查过了没有
    python3 chip.py sim hello                      从焊盘外面仿真 RTL；加 --net 仿真布完线的网表（computer 只能仿真网表）
    python3 chip.py sim ram                        只试 SRAM 宏的包装 rtl/ram.sv 和 rtl/mem_1rw.sv：和普通数组对着比
    python3 chip.py lint                           让 Verilator 给这里的设计文件挑一遍毛病
    python3 chip.py steps hello                    这次运行里每一步花了多久
    python3 chip.py tool python finish.py …        在同样的环境里直接运行某个工具或脚本

结果在 build/<设计>/<名字>/，和 asic/gds 里的一样：每一步一个带编号的目录，final/ 里是最后的版图。
运行工具的办法全都借 tools/gds.py 的，这里只换掉工艺库和目录。
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gds  # noqa: E402

PDK = "ihp-sg13g2"
PDK_HASH = "e73adb4045731ddec21634146d536380057f6a26"            # LibreLane 3.1.0 自己认的版本（它的 pdk_hashes.yaml）
PDK_ROOT = gds.HOME / "pdk" / "ciel" / "ihp-sg13" / "versions" / PDK_HASH
BUILD = HERE / "build"
SHARED = [HERE / "chip.yaml", HERE / "gen" / "ring.yaml"]
PY = [str(gds.VENV / "bin" / "python"), "-B"]


def env(jobs: int = 4) -> dict[str, str]:
    return gds.native_env(jobs) | {"PDK_ROOT": str(PDK_ROOT), "PDK": PDK, "PYTHONPATH": str(HERE / "plugin")}


def need() -> None:
    """工具、工艺库、焊盘环、打线焊盘，缺哪样说哪样；能自己做的就做。"""
    if not (gds.VENV / "bin" / "librelane").exists():
        sys.exit("还没有装好工具。先在课程根目录运行：python3 tools/setup_gds.py")
    if not (PDK_ROOT / PDK / "libs.ref" / "sg13g2_io").is_dir():
        sys.exit("还没有 IHP 的工艺库。先在课程根目录运行：python3 tools/setup_gds.py --ihp")
    if subprocess.run([sys.executable, "-B", str(HERE / "ring.py"), "--check"], stdout=subprocess.DEVNULL).returncode:
        subprocess.run([sys.executable, "-B", str(HERE / "ring.py")], check=True)
    if not (BUILD / "bondpad" / "bondpad_70x70.gds").exists():
        subprocess.run([*PY, str(HERE / "pcell.py"), "bondpad", str(BUILD / "bondpad")], check=True, env=env())
    if not (BUILD / "stubs").is_dir():
        stubs(BUILD / "stubs")


def stubs(out: Path) -> None:
    """SRAM 宏的空壳：只有端口，没有里面。双口宏的行为模型里有 real 变量，Yosys 读不了；综合本来也只要知道端口。"""
    out.mkdir(parents=True)
    for f in sorted((PDK_ROOT / PDK / "libs.ref" / "sg13g2_sram" / "verilog").glob("RM_IHPSG13_[12]P_*x*.v")):
        t = f.read_text(encoding="utf-8")
        head = re.search(r"^module .*?(?=^\s*(?://|`|\w+\s+#?\())", t, re.M | re.S)
        quiet = "/* verilator lint_off UNUSEDSIGNAL */\n/* verilator lint_off UNDRIVEN */\n"          # 空壳里的线当然没有人用
        (out / f.name).write_text(quiet + "(* blackbox *)\n" + head[0].rstrip() + "\nendmodule\n", encoding="utf-8")


def design_dir(design: str) -> Path:
    """designs/ 里的一个名字，或者别处的一个目录。"""
    for d in (HERE / "designs" / design, Path(design), ROOT / design):
        if (d / "config.yaml").exists():
            return d.resolve()
    sys.exit(f"没有这个设计：{design}。有的是：" + "、".join(sorted(p.parent.name for p in (HERE / "designs").glob("*/config.yaml"))))


def configs(design: str) -> list[Path]:
    """共用的在前，设计自己的在后，后面的说了算。目录里有 prepare.py 的，先运行它：它生成源文件的清单。"""
    d = design_dir(design)
    if not (d / "prepare.py").exists():
        return [*SHARED, d / "config.yaml"]
    out = BUILD / d.name / "files.yaml"
    subprocess.run([sys.executable, "-B", str(d / "prepare.py"), str(out)], check=True)
    return [*SHARED, out, d / "config.yaml"]


def flow_steps(design: str) -> list[str]:
    """这个设计的流程一共有哪些步骤，按先后排：问 LibreLane 自己。"""
    code = ("import sys; from librelane.flows import Flow; from librelane.config import Config; f = Flow.factory.get('Chip')\n"
            "for c in sys.argv[1:]:\n    m = Config.get_meta(c)\n    f = f.Substitute(m.substituting_steps) if m.substituting_steps else f\n"
            "print(*(s.id for s in f.Steps))")
    r = subprocess.run([*PY, "-c", code, *map(str, configs(design))], env=env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode:
        sys.exit("问不出流程的步骤：\n" + r.stderr.decode("utf-8", "replace")[-1500:])
    return r.stdout.decode().split()


def next_step(design: str, run: Path) -> str:
    """上次停在哪：最后一步做完了就是它的下一步，没做完就是它自己。"""
    ds, ids = gds.step_dirs(run), flow_steps(design)
    if not ds:
        sys.exit(f"{run.relative_to(ROOT)} 里还没有做完的步骤，没有地方可以接着跑")
    k = [s.lower().replace(".", "-") for s in ids].index(ds[-1].name.split("-", 1)[1]) + (ds[-1] / "state_out.json").exists()
    if k == len(ids):
        sys.exit("已经跑到头了")
    return ids[k]


def rewind(run: Path, step: str) -> Path:
    """退回到某一步之前：从这一步起，后面做过的全部删掉，返回这一步开始时的状态。

    LibreLane 自己的 --from 不管这些，它总是拿目录里最后的状态往下做。从时钟树重来，就会在旧的时钟树上再长一棵，还不报错。"""
    ds = gds.step_dirs(run)
    k = next((i for i, d in enumerate(ds) if d.name.split("-", 1)[1] == step.lower().replace(".", "-")), None)
    if k is None:
        sys.exit(f"这次运行里没有做过 {step}，没有地方可以重来。做过哪些步骤：python3 chip.py steps …")
    state = run / "tmp" / "rewind.json"
    state.parent.mkdir(exist_ok=True)
    state.write_text((ds[k] / "state_in.json").read_text(encoding="utf-8"), encoding="utf-8")
    for d in ds[k:]:
        shutil.rmtree(d)
    print(f"退回到第 {k} 步之后，重做 {step} 和后面的")
    return state


def run(design: str, a: dict) -> int:
    need()
    cfgs, ddir = configs(design), design_dir(design)
    name = design
    design = ddir.name
    out = BUILD / design / a["tag"]
    log = BUILD / design / (a["tag"] + ".log")
    if out.exists() and not a["from"]:
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    back = None
    if a["from"] == "next":
        a["from"] = next_step(name, out)
        print("接着跑：从", a["from"], "开始")
    elif a["from"]:
        back = rewind(out, a["from"])
    cmd = [*PY, "-m", "librelane", "--condensed", "--manual-pdk", "--pdk-root", str(PDK_ROOT), "--pdk", PDK,
           "--design-dir", str(ddir), "--force-run-dir", str(out), "-j", str(a["jobs"])]
    for c in a["config"]:
        cmd += ["-c", gds.cli_value(c)]
    if back:
        cmd += ["--with-initial-state", str(back)]
    for k in ("from", "to"):
        cmd += [f"--{k}", a[k]] if a[k] else []
    for s in a["skip"]:
        cmd += ["--skip", s]
    cmd += map(str, cfgs)
    print(f"LibreLane {gds.LIBRELANE}，工艺库 {PDK} {PDK_HASH[:8]}，设计 {design} → {out.relative_to(ROOT)}/", flush=True)
    t0, seen, last = time.time(), {d.name for d in gds.step_dirs(out)}, None
    with open(log, "wb") as f:
        p = subprocess.Popen(cmd, env=env(a["jobs"]), cwd=HERE, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        while True:                                              # 每出现一个新的步骤目录就打印一行
            rc = p.poll()
            for d in gds.step_dirs(out):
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
    print(f"用时 {gds.hms(time.time() - t0)}，退出码 {rc}；完整输出 {log.relative_to(ROOT)}")
    for t in gds.errors(text)[-24:]:
        print("  | " + t[:190])
    return rc


def lint() -> int:
    """Verilator 开到最严。焊盘环多关几样：IO 单元的电源脚本来就不在 RTL 里接，另外三样说的是工艺库自己的模型。"""
    need()
    io = [str(PDK_ROOT / PDK / "libs.ref" / "sg13g2_io" / "verilog" / "sg13g2_io.v"), "build/bondpad/bondpad_70x70.v",
          "-Wno-PINMISSING", "-Wno-SPECIFYIGN", "-Wno-TIMESCALEMOD", "-Wno-DECLFILENAME"]
    bad = 0
    for top, args in (("chip_core", ["designs/hello/chip_core.sv"]), ("ramtest", ["rtl/ram.sv", "designs/sram/ramtest.sv"]), ("mem_1rw", ["rtl/mem_1rw.sv"]),
                      ("chip_top", ["gen/chip_top.sv", "designs/hello/chip_core.sv", *io])):
        r = subprocess.run(["verilator", "--lint-only", "-Wall", "--quiet", "--top-module", top, "-y", "build/stubs", *args], cwd=HERE, env=env())
        print(f"{'FAIL' if r.returncode else 'PASS'}  lint {top}", flush=True)
        bad += r.returncode != 0
    return 1 if bad else 0


def simulate(name: str, files: list, defs: list[str]) -> tuple[bool, str]:
    """用 Icarus 编译、运行，返回（通过没有，它说了什么）。测试台打印 PASS 才算通过。"""
    out = BUILD / "sim" / f"{name}.vvp"
    out.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["iverilog", "-g2012", *dict.fromkeys(defs), "-s", "tb", "-o", str(out), *map(str, files)], env=env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode == 0:
        r = subprocess.run(["vvp", "-n", str(out)], env=env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = "\n".join(t for t in r.stdout.decode("utf-8", "replace").splitlines() if "$finish called" not in t)
    return r.returncode == 0 and "PASS" in text and "FAIL" not in text, text


def sim_ram(ram: Path = HERE / "rtl" / "ram.sv") -> tuple[bool, str]:
    v = PDK_ROOT / PDK / "libs.ref" / "sg13g2_sram" / "verilog"
    macros = [p for p in sorted(v.glob("RM_IHPSG13_[12]P_*x*.v")) if "core" not in p.name]
    return simulate("ram", [ram, HERE / "rtl" / "mem_1rw.sv", HERE / "tb" / "tb_ram.sv", *sorted(v.glob("RM_IHPSG13_*core*.v")), *macros], ["-DFUNCTIONAL"])


def silicon(models: list[Path]) -> list[Path]:
    """仿真网表用的模型：工艺库里的，改得更像真的硅片。触发器换成 tb/flops.v 里的；SRAM 出结果晚 0.5 ns，上电时的内容随机。"""
    own = HERE / "tb" / "flops.v"
    mine = re.findall(r"^module (\w+)", own.read_text(encoding="utf-8"), re.M)
    out = [own]
    (BUILD / "sim").mkdir(parents=True, exist_ok=True)
    for f in models:
        t = f.read_text(encoding="utf-8")
        for m in mine:
            t = re.sub(rf"^module {m}\b.*?^endmodule", "", t, flags=re.M | re.S)
        t = re.sub(r"assign ([AB]_DOUT) *=", r"assign #0.5 \1 =", t) if "core" in f.name else t
        t = re.sub(r"(reg\s*\[P_DATA_WIDTH-1:0\]\s*(\w+)\s*\[0:(.*)\];)", r"\1 integer w_; initial for (w_ = 0; w_ <= \3; w_ = w_ + 1) \2[w_] = {$random, $random};", t)
        out.append(BUILD / "sim" / f.name)
        out[-1].write_text(t, encoding="utf-8")
    return out


def sim(design: str, tag: str, net: bool) -> int:
    """测试台只看得见封装的引脚。要仿真的源文件从设计的 config.yaml 里取，所以和做版图用的是同一份。"""
    need()
    if design == "ram":
        ok, text = sim_ram()
        print(text)
        return 0 if ok else 1
    ddir, ref = design_dir(design), PDK_ROOT / PDK / "libs.ref"
    text = (ddir / "config.yaml").read_text(encoding="utf-8")
    block = re.search(r"^VERILOG_FILES:(.*?)(?=^\S)", text, re.M | re.S)           # 写成一行，或者一个文件一行
    if not block and not net:
        sys.exit(f"{ddir.name} 的 RTL 用 Verilator 仿真，在 computer/ 里；这里只仿真布完线的网表：加上 --net（make sim D={ddir.name} NET=1）")
    files = [(ddir / f).resolve() for f in re.findall(r"dir::([^\s,\]]+)", block[1])] if block else []
    defs = re.search(r"^VERILOG_DEFINES: \[(.*)\]", text, re.M)
    macros = re.findall(r"^  (RM_IHPSG13_\w+):", text, re.M)
    if net:
        done = sorted((BUILD / ddir.name / tag).glob("*-openroad-fillinsertion/chip_top.nl.v"))
        if not done:
            sys.exit("还没有布完线的网表，先 run 到 OpenROAD.FillInsertion 或者更后面")
        files = [*sorted((ref / "sg13g2_stdcell" / "verilog").glob("*.v")), BUILD / "bondpad" / "bondpad_70x70.v", done[-1]]
    files += [ref / "sg13g2_io" / "verilog" / "sg13g2_io.v", *(ref / "sg13g2_sram" / "verilog" / f"{m}.v" for m in macros)]
    for k in ("1P", "2P"):                                       # 每种宏的模型里都例化一个共用的内核
        files += sorted((ref / "sg13g2_sram" / "verilog").glob(f"RM_IHPSG13_{k}_core_*.v")) if any(f"_{k}_" in m for m in macros) else []
    d = [f"-D{x.strip()}" for x in (defs[1].split(",") if defs else [])] + ["-DFUNCTIONAL"]
    if net:
        lib = [f for f in files if PDK_ROOT in f.parents and "sg13g2_io" not in f.parts]
        files = [f for f in files if f not in lib] + silicon(lib)
    bench = HERE / "tb" / f"tb_{ddir.name}.sv"
    parts = ddir / "parts.f"                                     # 板子上别的器件的模型，一行一个，从课程根目录写起
    files += [ROOT / x for x in parts.read_text(encoding="utf-8").split()] if parts.exists() else []
    ok, text = simulate(ddir.name + ("_net" if net else ""), [*files, bench if bench.exists() else HERE / "tb" / "tb_hello.sv"], d)
    print(text)
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv[0] == "tool":
        exe = gds.VENV / "bin" / argv[1]
        cmd = [*PY, *argv[2:]] if argv[1] == "python" else [str(exe) if exe.exists() else argv[1], *argv[2:]]
        return subprocess.run(cmd, env=env()).returncode
    a: dict = {"tag": "run", "from": "", "to": "", "config": [], "skip": [], "jobs": 4}
    net = "--net" in argv
    argv = [t for t in argv if t != "--net"]
    rest, i = [], 0
    while i < len(argv):
        t = argv[i]
        if t in ("-c", "--config", "--skip"):
            a["skip" if t == "--skip" else "config"].append(argv[i + 1])
            i += 2
        elif t.startswith("--") and t[2:] in a:
            a[t[2:]] = int(argv[i + 1]) if t == "--jobs" else argv[i + 1]
            i += 2
        else:
            rest.append(t)
            i += 1
    if rest[0] == "run" and len(rest) == 2:
        return run(rest[1], a)
    if rest[0] == "sim" and len(rest) == 2:
        return sim(rest[1], a["tag"], net)
    if rest == ["lint"]:
        return lint()
    if rest[0] == "report" and len(rest) == 2:
        import report
        return report.report(BUILD / design_dir(rest[1]).name / a["tag"])
    if rest[0] == "steps" and len(rest) == 2:
        return gds.cmd_steps(BUILD / design_dir(rest[1]).name / a["tag"])
    if rest[0] == "flow" and len(rest) == 2:
        print("\n".join(f"{k:>3}  {s}" for k, s in enumerate(flow_steps(rest[1]), 1)))
        return 0
    print("不认识的命令：", " ".join(argv))
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
