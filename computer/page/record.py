#!/usr/bin/env python3
"""把要跑几分钟、几十分钟的仿真录下来，页面上翻看录音就行。源文件改过了，录音就作废。

    python3 -B page/record.py linux              重新录这一份；名字见 --list，可以写几个
    python3 -B page/record.py --check            每一份录音还是不是现在这些源文件的样子
    python3 -B page/record.py --show linux       打印录下来的文字
    python3 -B page/record.py --list             每一份是什么，录的时候用了多久

每份录音是 rec/名字.txt（文字）和 rec/名字.json（用了多久，还有每个源文件的指纹，注释不算）；linux 另外有时间线 .tsv 和三张截图。
所有指纹都没有变，录音当然有效。linux 的源文件变过的话，把前 1.2 秒机器时间重新仿真一遍：每一行字仍然在同一条指令上写出来，录音就还算数。
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMP, ROOT = HERE.parent, HERE.parents[1]
REC, B = COMP / "rec", COMP / "build/rec"
sys.path[:0] = [str(ROOT / "tools"), str(COMP / "sim"), str(COMP / "judge"), str(ROOT / "pcb/flow"), str(ROOT / "pcb/g1")]
from build import listed  # noqa: E402
from env import tool_env  # noqa: E402

PROBE = 1200                                                       # 毫秒，机器里的时间
LOGIN = "< Type ? for help.\n> r 4\n< g1 login:\n"
# I-cache、D-cache 各多少 KB，一行多少字节，几路
SWEEP = [(4, 4, 32, 2), (8, 4, 32, 2), (16, 4, 32, 2), (32, 4, 32, 2), (4, 8, 32, 2), (4, 16, 32, 2), (4, 32, 32, 2),
         (8, 8, 32, 2), (16, 16, 32, 2), (8, 8, 16, 2), (8, 8, 64, 2), (8, 8, 32, 1)]


# ───────────────────────── 帮手 ─────────────────────────
def make(*what: str) -> str:
    """在 computer/ 里做一样东西，中间文件都在 build/rec/ 里；不成功就停下。"""
    p = subprocess.run(["make", "-s", "-C", str(COMP), f"B={B.relative_to(COMP)}", *what], env=tool_env(), stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = tidy(p.stdout.decode("utf-8", "replace"))
    if p.returncode:
        raise SystemExit(f"FAIL  make {' '.join(what)}\n{text[-3000:]}")
    return text


def nameless(text: str) -> str:
    """内核的版本行里写着当年编译它的人和电脑：那是别人的名字，不存。"""
    return re.sub(r" \([\w.-]+@[\w.-]+\)", "", text)


CUT = "────────"                                                     # 一份录音里有两段的时候，中间隔着这一行


def raw(path: Path) -> str:
    """read_text 会把单独的回车也当成换行，一行就断成了两行，所以先去掉回车。"""
    return path.read_bytes().decode("utf-8", "replace").replace("\r", "")


def tidy(text: str) -> str:
    """去掉这台机器上的路径，去掉 vvp 的收尾行。"""
    text = text.replace(str(ROOT) + "/", "").replace("computer/build/rec/", "computer/build/")
    return "\n".join(t for t in text.replace("\r", "").split("\n") if "$finish called" not in t)


def clock(params=()) -> Path:
    from machine import build
    return build("c", "clock.cpp", params=params, out=B)


def linux_files() -> list[Path]:
    fixed = ["computer/rtl/boot.hex", "computer/rtl/font.hex", "computer/rtl/keys.hex", "computer/sim/main.cpp", "computer/sim/memory.h", "computer/sim/people.h",
             "computer/sim/play/linux.txt", "computer/judge/clock.cpp", "computer/judge/player.h", "soc/linux/soc.dts", "computer/sw/flash.py", "soc/sw/image.py"]
    folders = [COMP / "sw/linux", COMP / "sw/lib", COMP / "sw/apps/monitor", ROOT / "soc/linux/user", ROOT / "soc/sw/lib"]
    return [ROOT / f for f in listed("c", []) + fixed] + [p for d in folders for p in sorted(d.iterdir()) if p.is_file()]


def board_files(chip: str) -> list[Path]:
    import to_sv
    parts = [p for p in to_sv.model_files() if p.name != "ice40up5k_sg48.sv" or chip == "f"]
    own = [COMP / "rtl/g1_fpga.sv"] if chip == "f" else [COMP / "sim/own_chip.py"]
    return [ROOT / f for f in listed(chip, [])] + own + [Path(p) for p in parts] + [ROOT / "pcb/g1/out/g1_board.sv", COMP / "tb/tb_board.sv"]


BUS = ["soc/rtl/mbus_pkg.sv", "soc/rtl/mbus_rules.sv", "soc/bus/tb/mbus_watch.sv", "soc/bus/tb/mbus_master.sv", "computer/rtl/qspi_mem.sv", "computer/sim/parts/flash_w25q128.sv",
       "computer/sim/parts/psram_aps6404l.sv", "computer/page/tb_bus.sv"]


def fit_files() -> list[Path]:
    return [ROOT / f for f in listed("f", [])] + [COMP / "rtl/g1_fpga.sv", COMP / "pins.csv", COMP / "fpga/pins.py", *(COMP / f"rtl/{n}.hex" for n in ("boot", "font", "keys"))]


# ───────────────────────── 每一份怎么录：返回要存的文字 ─────────────────────────
def session() -> Path:
    """剧本是 sim/play/linux.txt 那一份，页面上多要一张画面：ls 之后。"""
    text, at = (COMP / "sim/play/linux.txt").read_text(encoding="utf-8"), "> vi /etc/issue\n"
    if text.count(at) != 1:
        raise SystemExit("sim/play/linux.txt 里没有 vi 那一行了，截图插在哪里要重新定")
    (B / "session.txt").write_text(text.replace(at, "shot linux_ls.png\n" + at), encoding="utf-8")
    return B / "session.txt"


def linux() -> str:
    make("build/rec/linuxflash.bin")
    shots = B / "shots"
    shots.mkdir(parents=True, exist_ok=True)
    p = subprocess.run([str(clock()), "--flash", str(B / "linuxflash.bin"), "--script", str(session()), "--shots", str(shots), "--log", str(B / "linux.log"),
                        "--max-ms", "90000", "--times", str(REC / "linux.tsv")], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        raise SystemExit(p.stdout)
    for n in ("2", "_ls", "3", "4"):                               # 第 1 张上有版本行，不存
        shutil.copyfile(shots / f"linux{n}.png", REC / f"linux{n}.png")
    (REC / "linux.tsv").write_text(nameless(raw(REC / "linux.tsv")), encoding="utf-8")
    said = nameless(raw(B / "linux.log"))
    return said + "\n" + [t for t in p.stdout.splitlines() if t.startswith("PASS")][0] + "\n"


def caches() -> str:
    make("build/rec/linuxflash.bin")
    script = B / "login.txt"
    script.write_text(LOGIN, encoding="utf-8")

    def one(k):
        i, d, line, ways = k
        params = [f"-GIC_BYTES={i << 10}", f"-GDC_BYTES={d << 10}", f"-GLINE_BYTES={line}", f"-GWAYS={ways}"]
        tag = "_".join(map(str, k))
        p = subprocess.run([str(clock(params)), "--flash", str(B / "linuxflash.bin"), "--script", str(script), "--max-ms", "60000", "--times", str(B / f"caches_{tag}.tsv")],
                           cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        m = re.search(r"PASS  变体 C，([\d.]+) 毫秒；处理器 (\d+) 个周期，(\d+) 条指令，CPI ([\d.]+)；PSRAM 选中 ([\d.]+)%", p.stdout)
        if not m:
            raise SystemExit(f"{k}：{p.stdout[-800:]}")
        return f"{i:>3} {d:>3} {line:>4} {ways:>3}   {float(m[1]) / 1000:7.3f}   {int(m[2]):>10} {int(m[3]):>9}   {m[4]:>5}   {m[5]:>5}"
    with ThreadPoolExecutor(3) as ex:
        rows = list(ex.map(one, SWEEP))
    return "I-KB D-KB 行 路    登录（秒）       周期      指令     CPI   PSRAM忙（%）\n" + "\n".join(rows) + "\n"


def board(chip: str) -> str:
    """板子是 pcb/g1/out/g1_board.sv，从 KiCad 的网表生成的那一份。和 make -C pcb/g1 full 一样，只是中间文件放在我们这里。"""
    import to_sv
    net = " ".join(str(Path(p).relative_to(ROOT)) for p in (ROOT / "pcb/g1/out/g1_board.sv", *to_sv.board_files()))
    return make("board", f"CHIP={chip}", f"NET={net}", "PLUS=+quick")


def bus() -> str:
    B.mkdir(parents=True, exist_ok=True)
    vvp = B / "tb_bus.vvp"
    for cmd in (["iverilog", "-g2012", "-s", "tb_bus", "-o", str(vvp), *BUS], ["vvp", "-n", str(vvp)]):
        p = subprocess.run(cmd, cwd=ROOT, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if p.returncode or "ERROR" in p.stdout:
            raise SystemExit(p.stdout[-2000:])
    return tidy(p.stdout)


def fit() -> str:
    return make("fit") + make("seeds") + make("bits")


# 每一块多大：综合时不打散层次，数每个模块里有多少个单元，再沿着层次往上加（一个模块用了几次就算几次）。
# 这样加起来比整机大：打散以后，工具还能跨着模块化简
BLOCKS = {"处理器": ("core_multi",), "终端": ("term",), "互连": ("mbus_xbar", "mbus_apb", "mem2mbus"), "存储器控制器": ("qspi_mem",), "串口": ("uart16550",), "存储卡的 SPI": ("spi",), "GPIO": ("gpio",),
          "键盘这一路": ("ps2_kbd", "cursor_reply", "line_merge"), "片上内存的接口": ("mbus_sram",), "时钟计数": ("mtime",), "声音": ("sound",)}


def cost() -> str:
    files = " ".join([*listed("f", []), "computer/rtl/g1_fpga.sv"])
    p = subprocess.run(["yosys", "-p", f"read_verilog -sv -defer {files}; synth_ice40 -device u -dsp -abc9 -noflatten -top g1_fpga; stat"], cwd=ROOT, env=tool_env(), stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, errors="replace")
    if p.returncode:
        raise SystemExit(p.stdout[-2000:])
    B.mkdir(parents=True, exist_ok=True)
    (B / "cost.log").write_text(p.stdout, encoding="utf-8")
    part = p.stdout.rsplit("Printing statistics", 1)[1]
    mods = {m[1]: m[2] for m in re.finditer(r"^=== (\S+) ===\n(.*?)(?=^===|\Z)", part, re.M | re.S) if m[1] != "design"}

    def short(name: str) -> str:
        return re.sub(r"^\$paramod(\$[0-9a-f]+)?\\", "", name).split("\\")[0]

    def roll(name: str) -> tuple[int, int]:
        lut = ff = 0
        for n, kind in re.findall(r"^\s*(\d+)\s+(?:[\d.e+-]+\s+)?(\S+)\s*$", mods[name], re.M):
            if kind == "SB_LUT4":
                lut += int(n)
            elif kind.startswith("SB_DFF"):
                ff += int(n)
            elif kind in mods:
                x, y = roll(kind)
                lut, ff = lut + int(n) * x, ff + int(n) * y
        return lut, ff

    soc = next(n for n in mods if short(n) == "g1_soc")
    inside = {short(k): roll(k) for _, k in re.findall(r"^\s*(\d+)\s+(?:[\d.e+-]+\s+)?(\S+)\s*$", mods[soc], re.M) if k in mods}
    rows = {name: tuple(sum(inside[m][i] for m in which) for i in (0, 1)) for name, which in BLOCKS.items()}
    whole = roll("g1_fpga")
    rows["其余"] = tuple(whole[i] - sum(v[i] for v in rows.values()) for i in (0, 1))
    rows["合计"] = whole
    return "块\t查找表\t触发器\n" + "".join(f"{k}\t{v[0]}\t{v[1]}\n" for k, v in rows.items())


def screens() -> str:
    """页面上的几张画面，都是从 VGA 信号里收下来的。最后两张用了练习的参考答案。"""
    out = []
    for play, chip, shots in (("first", "f", ["first"]), ("snake", "f", ["snake2"]), ("colors", "f", ["colors"]), ("check", "f", ["check"])):
        out.append(make("run", f"CHIP={chip}", f"PLAY={play}", "ARGS=--quiet"))
        for n in shots:
            shutil.copyfile(B / f"shots/{chip}/{n}.png", REC / f"{n}.png")
    make("ex-follow", "SOL=1")
    make("ex-fat", "SOL=1", "CARDS=10")
    for play, mine in (("mygame", ""), ("mycard", "ps2 status")):               # 前一张在没有改过的芯片上，后一张换了接收器和状态行
        out.append(make("my-machine", "SOL=1", f"MINE={mine}", f"PLAY={play}", "ARGS=--quiet"))
        shutil.copyfile(B / f"shots/f/{play}.png", REC / f"{play}.png")
    return "\n".join(t for t in "\n".join(out).split("\n") if t.strip()) + "\n"


def screen_files() -> list[Path]:
    plays = [COMP / f"sim/play/{n}.txt" for n in ("first", "snake", "colors", "check", "mygame", "mycard")]
    mine = [COMP / f for f in ("sol/status/vga_text.sv", "sol/follow.c", "sol/fat.c", "judge/plumb.py", "judge/fat.h", "judge/card.c", "judge/card.txt", "judge/mkfat.py")]
    return fit_files() + [COMP / f"sim/{n}" for n in ("main.cpp", "memory.h", "people.h")] + sorted(p for d in ("lib", "apps/monitor", "apps/snake", "apps/colors", "apps/check") for p in (COMP / "sw" / d).iterdir()) + plays + mine


def slim() -> str:
    """练习 slim：先交胖的那一份，再交参考答案。"""
    out = []
    for sol in ("", "SOL=1"):
        out += [CUT] if sol else []
        p = subprocess.run(["make", "-s", "-C", str(COMP), f"B={B.relative_to(COMP)}", "ex-slim", *([sol] if sol else [])], env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if (p.returncode == 0) != bool(sol):
            raise SystemExit(f"ex-slim {sol} 的结果和预想的不一样\n{p.stdout[-1500:]}")
        out += [t for t in tidy(p.stdout).split("\n") if "单元" in t or "查找表" in t or t.startswith("PASS  s")]
    return "\n".join(out) + "\n"


def back() -> str:
    text = make("back", "ARGS=--quiet") + make("run", "CHIP=f", "PLAY=monitor", "ARGS=--quiet --stats")
    same = (B / "shots/back/monitor.png").read_bytes() == (B / "shots/f/monitor.png").read_bytes()
    if not same:
        raise SystemExit("两台机器的截图不一样")
    broken = subprocess.run(["make", "-s", "-C", str(COMP), f"B={B.relative_to(COMP)}", "back", "FLIP=1", "ARGS=--quiet"], env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if broken.returncode == 0:
        raise SystemExit("ROM 改错了几位，居然照样开机")
    return text + "两台机器在 1698.4 毫秒的截图一个字节也不差\n── FLIP=1：三块 ROM 各改错一位\n" + "\n".join(tidy(broken.stdout).split("\n")[:4]) + "\n"


# 名字：(说明，怎么录，依赖哪些文件)
RUNS = {
    "linux": ("变体 C 从 flash 启动 Linux，在键盘上登录、敲命令、关机", linux, linux_files),
    "caches": ("换 12 种 cache，各启动一次 Linux，到登录提示为止", caches, linux_files),
    "board_f": ("KiCad 的网表，座子里是 FPGA，走完整个剧情", lambda: board("f"), lambda: board_files("f")),
    "board_c": ("同一份网表，座子里换成自己的芯片", lambda: board("c"), lambda: board_files("c")),
    "wiring": ("板子上故意接错 11 处，各仿真一次", lambda: make("caught-board"), lambda: board_files("f") + [COMP / "tb/g1_board.sv", COMP / "bugs/bugs.txt"]),
    "screens": ("页面上的几张屏幕画面", screens, screen_files),
    "bus": ("两片存储器，一次读写 1 到 64 个字，各要多少个周期", bus, lambda: [ROOT / f for f in BUS]),
    "fit": ("综合、布局布线，六个种子，做出位流", fit, fit_files),
    "slim": ("练习 slim：装不下的那一份，和装得下的那一份", slim, lambda: fit_files() + [COMP / f for f in ("ex/slim/vga_text.sv", "sol/status/vga_text.sv", "judge/fit.py", "judge/plumb.py")]),
    "cost": ("变体 F 的每一块用了多少个查找表、触发器", cost, fit_files),
    "caught": ("RTL 上故意改错 30 处，各查一遍", lambda: make("caught"), lambda: linux_files()[:len(listed("c", []))] + fit_files() + [COMP / "bugs/bugs.txt"]),
    "back": ("位流读回来变成门，再开机一次", back, lambda: fit_files() + [COMP / "fpga/readback.py", COMP / "sim/main.cpp", COMP / "sim/play/monitor.txt"]),
}


# ───────────────────────── 指纹 ─────────────────────────
def digest(path: Path) -> str:
    """去掉注释和空白再算：只改注释，不算改动。"""
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix in (".sv", ".v", ".h", ".c", ".cpp", ".S", ".vlt"):
        text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
        text = "\n".join(re.sub(r"//.*", "", t) for t in text.split("\n"))
    elif path.suffix == ".py":
        text = "\n".join(re.sub(r"(^|\s)#.*", "", t) for t in text.split("\n"))
    return hashlib.sha256(re.sub(r"\s+", " ", text).encode()).hexdigest()[:16]


def prints(name: str) -> dict[str, str]:
    return {str(f.resolve().relative_to(ROOT)): digest(f) for f in RUNS[name][2]()}


# ───────────────────────── 录、查 ─────────────────────────
def record(name: str) -> None:
    note, how, _ = RUNS[name]
    print(f"── 录 {name}：{note}", flush=True)
    REC.mkdir(exist_ok=True)
    B.mkdir(parents=True, exist_ok=True)
    before, t = prints(name), time.time()
    text = how()
    wall = time.time() - t
    (REC / f"{name}.txt").write_text(text, encoding="utf-8")
    info = {"note": note, "seconds": round(wall), "inputs": before}
    (REC / f"{name}.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"存好了：rec/{name}.txt，用了 {wall:.0f} 秒", flush=True)


def rows(path: Path) -> list[str]:
    """时间线里前 PROBE 毫秒的那几行：第几条指令、写了什么。"""
    out = []
    for t in nameless(raw(path)).split("\n"):
        f = t.split("\t", 2)
        if len(f) == 3 and float(f[0]) < PROBE - 100:
            out.append(f[1] + "\t" + f[2])
    return out


def check(name: str) -> bool:
    if not (REC / f"{name}.json").exists():
        print(f"过期  {name}：还没有录。python3 -B page/record.py {name}")
        return False
    old, now = json.loads((REC / f"{name}.json").read_text(encoding="utf-8"))["inputs"], prints(name)
    changed = [k for k in sorted({*old, *now}) if old.get(k) != now.get(k)]
    if not changed:
        print(f"一致  {name}：{len(now)} 个文件都和录的时候一样")
        return True
    what = "、".join(changed[:3]) + (f" 等 {len(changed)} 个文件" if len(changed) > 3 else "")
    if name == "linux":
        make("build/rec/linuxflash.bin")
        subprocess.run([str(clock()), "--flash", str(B / "linuxflash.bin"), "--script", str(session()), "--shots", str(B), "--max-ms", str(PROBE),
                        "--times", str(B / "probe.tsv")], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        a, b = rows(REC / "linux.tsv"), rows(B / "probe.tsv")
        if len(a) > 5 and a == b:
            print(f"一致  {name}：{what} 变过；重新仿真前 {PROBE / 1000} 秒，{len(a)} 行字仍然在同一条指令上")
            return True
    print(f"过期  {name}：{what} 变了。重新录：python3 -B page/record.py {name}")
    return False


def main() -> int:
    args = sys.argv[1:]
    if args == ["--list"]:
        for k, v in RUNS.items():
            j = REC / f"{k}.json"
            took = f"录了 {json.loads(j.read_text(encoding='utf-8'))['seconds']:>4} 秒" if j.exists() else "还没有录"
            print(f"{k:<8} {took}  {v[0]}")
        return 0
    if args[:1] == ["--show"] and len(args) == 2 and args[1].split(":")[0] in RUNS:              # slim:2 是第二段
        name, _, part = args[1].partition(":")
        text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", (REC / f"{name}.txt").read_text(encoding="utf-8"))
        print(text.split(CUT + "\n")[int(part) - 1] if part else text, end="")
        return 0
    if args[:1] == ["--check"]:
        return 0 if all([check(n) for n in (args[1:] or RUNS)]) else 1
    if not args or any(n not in RUNS for n in args):
        print(__doc__)
        return 2
    for n in args:
        record(n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
