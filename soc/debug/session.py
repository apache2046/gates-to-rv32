#!/usr/bin/env python3
"""session —— 从头到尾的一次调试：开一块“板子”（仿真），开 OpenOCD，让 GDB 照剧本走一遍，最后把三样都关掉。

    python3 -B session.py first              跑 sessions/first.gdb，打印 GDB 里看到的一切
    python3 -B session.py live               sessions/live.tcl 是只用 OpenOCD 的剧本，不开 GDB
    python3 -B session.py --live scores      不要剧本：你自己在 GDB 里敲命令，退出 GDB 时一起收拾干净
后面可以加：
    --board      另外打印板子的屏幕（串口）
    --openocd    另外打印 OpenOCD 说了什么
    --only       不要 GDB 的那一段，只打印上面两样
    --check      只核对 expect，打印一行 PASS 或 FAIL
    --stats      处理器放开过几次，JTAG 上走了多少趟扫描
    scans=board+20:9         JTAG 上从最后一次提到这个地址起的 9 趟扫描，翻译过的（全部在 build/名字.jtag.log 里）
    hw=…  swap=…  sim=…  board=…      顶替剧本里的同名设置

剧本开头的注释是设置：
    # board: forever        板子上已经在跑哪个程序（sw/apps/ 里的）；不写就是一块空板子，RAM 里只有一条“原地打转”；none 是没有板子
    # elf: scores           GDB 从哪个程序读函数名、变量名、行号；不写就和 board 一样
    # make: APP=debug/ex/stuck.c OPT=-Og     编译程序时给 ../Makefile 的变量
    # hw: -GDC_WRITEBACK=0  硬件的参数          # swap: bugs/x__y.sv    换上一份写错的
    # sim: --jtag-div 1     给仿真的选项        # openocd: -c "…"       给 OpenOCD 的选项        # cfg: 文件  代替 openocd.cfg
    # after: 0.5            板子先自己跑这么多秒，再接上调试器
    # symbols: found        .tcl 剧本用到的变量：$found 就是它的地址
    # expect: 文字          输出里必须有这一句（可以写几行）；没有就算失败
端口每次都挑没有人用的，打印时写回文档里用的 3333 和 9824；三个程序自己都带着时间限制，这个脚本就算被杀掉，它们也会结束。
"""
from __future__ import annotations

import os
import re
import shlex
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOC = HERE.parent
ROOT = SOC.parent
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

BUILD = HERE / "build"
FOREVER = "1000000000000"                                    # 处理器会被停住很久：--stuck、--max 不能再起作用
KEYS = "board|elf|make|hw|swap|sim|cfg|openocd|symbols|after|expect|time"


class Failed(Exception):
    pass


class Bench:
    """开着的那几个程序。每个都在自己的进程组里，用完一起收拾。"""

    def __init__(self, name: str, limit: int) -> None:
        self.name, self.limit, self.running = name, limit, []
        BUILD.mkdir(exist_ok=True)

    def log(self, what: str) -> Path:
        return BUILD / f"{self.name}.{what}.log"

    def said(self, what: str) -> str:
        return self.log(what).read_text(encoding="utf-8", errors="replace") if self.log(what).exists() else ""

    def start(self, what: str, cmd: list[str], keys: Path = Path(os.devnull), log: str = "") -> subprocess.Popen:
        """运行一个程序，输出写到 build/ 里。log 不空的时候，标准错误另外写一份"""
        with open(self.log(what), "wb") as out, open(self.log(log or what), "ab") as err, open(keys, "rb") as typed:
            p = subprocess.Popen(cmd, cwd=HERE, env=tool_env(), stdin=typed, stdout=out, stderr=err if log else subprocess.STDOUT, start_new_session=True)
        self.running.append(p)
        return p

    def wait_for(self, what: str, p: subprocess.Popen, pattern: str) -> re.Match:
        """等这个程序打印出某一句话；它自己先结束了，就把它说的话交出去。"""
        end = time.monotonic() + self.limit
        while time.monotonic() < end:
            over = p.poll() is not None
            m = re.search(pattern, self.said(what))
            if m:
                return m
            if over:
                raise Failed("" if what == "openocd" else self.said(what))
            time.sleep(0.02)
        raise Failed(f"{what} 等了 {self.limit} 秒也没有准备好")

    def close(self) -> None:
        """后开的先关：GDB，OpenOCD，最后是板子。OpenOCD 一断开，板子会自己结束（--jtag-once），把日志写完整。"""
        for p in reversed(self.running):
            for sig in (None if p is self.running[0] else signal.SIGTERM, signal.SIGTERM, signal.SIGKILL):
                if p.poll() is None and sig:
                    try:
                        os.killpg(p.pid, sig)
                    except (ProcessLookupError, PermissionError):
                        pass
                try:
                    p.wait(timeout=3)
                    break
                except subprocess.TimeoutExpired:
                    pass


def tidy(text: str, ports: dict[str, str]) -> str:
    """把这一次碰巧用到的端口写回文档里的那两个，路径只留课程目录里面的部分。"""
    for ours, usual in ports.items():
        text = re.sub(rf"(?<=[:\s]){ours}\b", usual, text)
    return text.replace(str(ROOT) + "/", "").strip("\n")


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, cwd=SOC, env=tool_env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        raise Failed(p.stderr + p.stdout)
    return p.stdout


def play(name: str, script: Path | None, conf: dict[str, list[str]], bench: Bench, ports: dict[str, str]) -> tuple[str, int]:
    """开板子、开 OpenOCD、跑剧本。返回看到的文字和退出码。"""
    one = lambda key, default="": conf.get(key, [default])[0]        # noqa: E731
    board = one("board", "park")
    elf = one("elf", board)

    # ── 编译 ──
    for app in {board, elf} - {"park", "none"}:
        run(["make", "-s", "B=debug/build", *shlex.split(one("make")), f"elf-{app}"])
    program = "park.hex" if board == "park" else f"build/{board}.elf"
    for old in BUILD.glob(f"{bench.name}.*.log"):
        old.unlink()

    # ── 板子 ──
    rbb = "9"                                                                   # 没有板子的时候：这个端口上没有人
    if board != "none":
        swaps = [x for s in conf.get("swap", []) if s for x in ("--swap", s)]
        sim = "../" + run([sys.executable, "-B", "sim/build.py", "-GHAS_JTAG=1", *shlex.split(one("hw")), *swaps]).split()[-1]
        b = bench.start("board", [sim, "--stuck", FOREVER, "--max", FOREVER, "--jtag", "0", "--jtag-once", "--jtag-limit", str(bench.limit + 30),
                                  "--jtag-log", f"build/{bench.name}.jtag.log", *shlex.split(one("sim")), program])
        rbb = bench.wait_for("board", b, r"JTAG：在 127\.0\.0\.1:(\d+)")[1]
        time.sleep(float(one("after", "0")))
    ports[rbb] = "9824"

    # ── OpenOCD ──
    cmd = ["openocd", "-c", f"set RBB_PORT {rbb}", "-c", "set GDB_PORT 0", "-c", f"after {(bench.limit + 30) * 1000} shutdown"]
    if script and script.suffix == ".tcl":
        table = run(["riscv-none-elf-nm", f"debug/build/{elf}.elf"]) if one("symbols") else ""
        where = {parts[2]: parts[0] for parts in map(str.split, table.splitlines()) if len(parts) == 3}
        for s in one("symbols").split():
            cmd += ["-c", f"set {s} 0x{where[s]}"]
        o = bench.start("tcl", [*cmd, "-f", one("cfg", "openocd.cfg"), *shlex.split(one("openocd")), "-f", str(script.relative_to(HERE))], log="openocd")
        o.wait(timeout=bench.limit)
        return bench.said("tcl"), o.returncode
    o = bench.start("openocd", [*cmd, "-f", one("cfg", "openocd.cfg"), *shlex.split(one("openocd"))])
    gdb_port = bench.wait_for("openocd", o, r"Listening on port (\d+) for gdb")[1]
    ports[gdb_port] = "3333"

    # ── GDB ──
    gdb = ["riscv-none-elf-gdb", "-nx", "-q", "-ex", "set confirm off", "-ex", "set width 120", "-ex", "set height 0", "-ex", "set tcp connect-timeout 60"]
    if not script:
        print(f"板子和 OpenOCD 都开好了。板子的屏幕在 soc/debug/build/{bench.name}.board.log 里。用完了敲 quit", flush=True)
        signal.signal(signal.SIGINT, signal.SIG_IGN)                             # Ctrl-C 是给 GDB 的
        back = lambda: signal.signal(signal.SIGINT, signal.SIG_DFL)              # noqa: E731
        return "", subprocess.run([*gdb, "-ex", f"target extended-remote localhost:{gdb_port}", f"build/{elf}.elf"], cwd=HERE, env=tool_env(), preexec_fn=back).returncode
    # 剧本从标准输入一行一行喂进去，和人敲的一样：出一条提示符，读一行，做完再出下一条。
    # GDB 不会把读到的命令印出来，所以下面替它补在提示符后面
    typed = [t for t in script.read_text(encoding="utf-8").splitlines() if t.strip() and not t.startswith("#")]
    keys = BUILD / f"{bench.name}.in"
    keys.write_text("\n".join(typed).replace("localhost:3333", f"localhost:{gdb_port}") + "\n", encoding="utf-8")
    g = bench.start("gdb", [*gdb, f"build/{elf}.elf"], keys)
    late = ""
    try:
        rc = g.wait(timeout=bench.limit)
    except subprocess.TimeoutExpired:
        late, rc = f"（{bench.limit} 秒还没有走完）\n", 1
    first, *rest = bench.said("gdb").split("(gdb) ")
    return "".join(f"(gdb) {t}\n{answer}" for t, answer in zip(typed, rest)) + late, rc


def main(argv: list[str]) -> int:
    flags = {a for a in argv if a.startswith("--")}
    given = dict(a.split("=", 1) for a in argv if re.match(rf"({KEYS}|scans)=", a))
    scans = given.pop("scans", "")
    names = [a for a in argv if not a.startswith("--") and "=" not in a]
    if not names or "--help" in flags:
        print(__doc__)
        return 0 if "--help" in flags else 2
    name = names[0]
    script = None if "--live" in flags else next((p for p in (HERE / f"sessions/{name}.gdb", HERE / f"sessions/{name}.tcl", HERE / name) if p.is_file()), None)
    if not script and "--live" not in flags:
        print(f"没有这个剧本：sessions/{name}.gdb", file=sys.stderr)
        return 2
    conf: dict[str, list[str]] = {} if script else {"elf": [name]}
    for line in script.read_text(encoding="utf-8").splitlines() if script else []:
        m = re.fullmatch(rf"#\s*({KEYS}):\s*(.*)", line)
        if m:
            conf.setdefault(m[1], []).append(m[2].strip())
    conf.update({k: [v] for k, v in given.items()})

    bench = Bench(Path(name).stem, int(conf.get("time", ["120" if script else "3600"])[0]))
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    signal.signal(signal.SIGHUP, lambda *_: sys.exit(129))
    ports: dict[str, str] = {}
    try:
        out, rc = play(name, script, conf, bench, ports)
    except Failed as e:
        out, rc = str(e), 1
    except subprocess.TimeoutExpired:
        out, rc = f"（{bench.limit} 秒还没有走完）\n", 1
    finally:
        bench.close()

    parts = {"GDB": tidy(out, ports), "板子的屏幕": tidy(bench.said("board"), ports), "OpenOCD": tidy(bench.said("openocd"), ports)}
    missing = [t for t in conf.get("expect", []) if t not in "\n".join(parts.values())]
    if "--check" not in flags and script:
        if "--only" not in flags and parts["GDB"]:
            print(parts["GDB"])
        for flag, title in (("--board", "板子的屏幕"), ("--openocd", "OpenOCD")):
            if flag in flags:
                print((f"── {title} ──\n" if "--only" not in flags else "") + parts[title])
    log = bench.said("jtag").splitlines()
    if scans:
        symbol, offset, count = re.fullmatch(r"(\w+)\+(\d+):(\d+)", scans).groups()
        elf = conf.get("elf", conf.get("board"))[0]
        base = next(int(t.split()[0], 16) for t in run(["riscv-none-elf-nm", f"debug/build/{elf}.elf"]).splitlines() if t.split()[-1] == symbol)
        at = max(i for i, t in enumerate(log) if f"{base + int(offset):08x}" in t)
        shown_scans = [t for t in log[at:] if "  ir  11" not in t]                       # OpenOCD 每次都重新选一遍 dmi，略去
        print("\n".join(t.rstrip() for t in shown_scans[:int(count)]))
    if "--stats" in flags:
        went = sum("resumereq" in t for t in log)
        print(f"处理器放开过 {went} 次；JTAG 上 {len(log)} 趟扫描，{int(log[-1].split()[1]):,} 个 tck")
    for t in missing:
        print(f"FAIL  {name}：输出里没有“{t}”" + ("" if "--check" not in flags else "\n" + "\n".join(f"── {k} ──\n{v}" for k, v in parts.items())))
    if "--check" in flags and not missing:
        print(f"PASS  {name}" if conf.get("expect") else f"FAIL  {name}：剧本里没有写 expect，查不出对错")
        rc = 0 if conf.get("expect") else 1
    return 1 if missing else 0 if conf.get("expect") else rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
