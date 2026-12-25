#!/usr/bin/env python3
"""把要跑几分钟的仿真录下来，以后翻看录音就行；硬件或者映像改过了，录音就作废。

    python3 -B record.py boot                重新录这一份（boot raw c2 c4 c8 c16 c32，或者 all）
    python3 -B record.py --check             每一份录音还是不是现在这套硬件、这个映像的样子
    python3 -B record.py --show boot         把录下来的屏幕输出打印出来
    python3 -B record.py --list              每一份是什么

每份录音三个文件：rec/名字.txt 是仿真程序的全部输出，rec/名字.tsv 是时间线，rec/名字.json 记着当时用的硬件参数和每个源文件的指纹。
检查分两步。所有指纹都没变，录音当然有效。有文件变过，就把前 400 万个周期重新仿真一遍（一两秒）：
输出的每一行都还在同一个周期、同一条指令上，说明改动没有碰到这次启动用到的东西，录音仍然有效；否则要重录。
"""
from __future__ import annotations

import hashlib
import json
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOC, ROOT = HERE.parent, HERE.parents[1]
REC = HERE / "rec"
RAM = {"RAM_BYTES": 64 << 20, "RAM_LATENCY": 10}
PROBE = 4_000_000


def caches(kib: int) -> dict:
    return {**RAM, "IC_BYTES": kib << 10, "DC_BYTES": kib << 10}


# 名字: (说明, 硬件参数, 映像, 仿真程序的选项, 应当有的退出码)
RUNS = {
    "boot": ("修好的内核，逐条对照：启动、登录、执行几条命令、关机", RAM, "linux", ["--lockstep", "--script", "session.txt"], 0),
    "raw": ("没有修过的内核，逐条对照：停在第一条对不上的指令", RAM, "raw", ["--lockstep", "--script", "session.txt"], 1),
    **{f"c{k}": (f"I-cache 和 D-cache 各 {k} KiB，启动到登录提示", caches(k), "linux", ["--until", "login: "], 3) for k in (2, 4, 8, 16, 32)},
}


def bare(path: Path) -> bytes:
    """去掉注释和空白：只改注释，不算改动"""
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return " ".join(re.sub(r"(//|^\s*#).*", "", line) for line in text.split("\n")).replace("  ", " ").encode()


def digest(data: bytes) -> str:
    return hashlib.sha256(re.sub(rb"\s+", b" ", data)).hexdigest()[:16]


def loaded(path: Path) -> bytes:
    """ELF 里真正装进内存的内容。符号表里有编译器临时文件的名字，每编译一次都不一样，不能算进指纹"""
    data = path.read_bytes()
    at, (size, count) = struct.unpack_from("<I", data, 28)[0], struct.unpack_from("<HH", data, 42)
    out = b""
    for i in range(count):
        kind, offset, _, paddr, length = struct.unpack_from("<5I", data, at + i * size)
        if kind == 1:                                       # PT_LOAD
            out += struct.pack("<II", paddr, length) + data[offset:offset + length]
    return out


def build(name: str) -> Path:
    args = [f"-G{k}={v}" for k, v in RUNS[name][1].items()]
    p = subprocess.run([sys.executable, "-B", "sim/build.py", *args], cwd=SOC, stdout=subprocess.PIPE, text=True)
    if p.returncode:
        raise SystemExit("record.py：编译失败")
    return SOC / p.stdout.strip()


def prints(name: str) -> dict[str, str]:
    """这份录音依赖的每样东西的指纹"""
    _, hw, image, options, _ = RUNS[name]
    args = [f"-G{k}={v}" for k, v in hw.items()]
    p = subprocess.run([sys.executable, "-B", "sim/build.py", "--list", *args], cwd=SOC, stdout=subprocess.PIPE, text=True, check=True)
    files = [Path(f) for f in p.stdout.split() if Path(f).suffix in (".sv", ".v")]
    files += [SOC / "sim" / f for f in ("soc_tb.cpp", "terminal.cpp", "timeline.cpp")]
    out = {str(f.resolve().relative_to(ROOT)): digest(bare(f)) for f in files}
    out[f"映像 build/{image}.elf"] = hashlib.sha256(loaded(HERE / f"build/{image}.elf")).hexdigest()[:16]
    for a in options:
        if a.endswith(".txt"):
            out[f"剧本 {a}"] = digest((HERE / a).read_bytes())
    return out


def rows(path: Path, limit: int) -> list[str]:
    """时间线里前 limit 个周期的那几行：周期、指令、文字"""
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").split("\n"):
        head, _, text = line.partition("\t")
        if head and int(head.split()[0]) < limit:
            out.append(" ".join(head.split()[:2]) + " " + text)
    return out


def simulate(name: str, timeline: Path, extra: list[str], echo: bool) -> tuple[int, str, float]:
    _, _, image, options, _ = RUNS[name]
    cmd = [str(build(name)), "--stats", *options, "--timeline", str(timeline), *extra, f"build/{image}.elf"]
    t0, text = time.time(), ""
    with subprocess.Popen(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL) as p:
        for raw in p.stdout:
            line = raw.decode("utf-8", "replace").replace("\r", "")
            text += line
            if echo:
                print(line, end="", flush=True)
    return p.returncode, text, time.time() - t0


def record(name: str) -> bool:
    note, hw, _, _, want = RUNS[name]
    print(f"── 录 {name}：{note}", flush=True)
    REC.mkdir(exist_ok=True)
    before, code, text, wall = prints(name), *simulate(name, REC / f"{name}.tsv", [], True)
    if want is not None and code != want:
        print(f"FAIL  {name}：退出码 {code}，应当是 {want}，没有存")
        return False
    (REC / f"{name}.txt").write_text(text, encoding="utf-8")
    info = {"note": note, "hardware": hw, "exit": code, "wall_seconds": round(wall, 1), "inputs": before}
    (REC / f"{name}.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"存好了：rec/{name}.txt、.tsv、.json，用了 {wall:.0f} 秒")
    return True


def check(name: str) -> bool:
    if not (REC / f"{name}.json").exists():
        print(f"过期  {name}：还没有录。python3 -B record.py {name}")
        return False
    info, now = json.loads((REC / f"{name}.json").read_text(encoding="utf-8")), prints(name)
    old = info["inputs"]
    changed = [k for k in sorted({*old, *now}) if old.get(k) != now.get(k)]
    if not changed and info["hardware"] == {k: v for k, v in RUNS[name][1].items()}:
        print(f"一致  {name}：{len(now)} 个文件都和录的时候一样")
        return True
    what = "、".join(changed[:3]) + (f" 等 {len(changed)} 个文件" if len(changed) > 3 else "")
    if any(k.startswith(("映像", "剧本")) for k in changed):
        print(f"过期  {name}：{what} 变了。重新录：python3 -B record.py {name}")
        return False
    probe = HERE / f"build/probe_{name}.tsv"
    simulate(name, probe, ["--max", str(PROBE)], False)
    a, b = rows(REC / f"{name}.tsv", PROBE - 400_000), rows(probe, PROBE - 400_000)
    if a and a == b:
        print(f"一致  {name}：{what} 变过，重新仿真前 {PROBE // 1_000_000} 百万个周期，{len(a)} 行输出仍然一行不差")
        return True
    k = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    print(f"过期  {name}：{what} 变过，第 {k + 1} 行输出的时刻已经不同。重新录：python3 -B record.py {name}")
    return False


def main() -> int:
    args = sys.argv[1:]
    if args == ["--list"]:
        print("\n".join(f"{k:<6}{v[0]}" for k, v in RUNS.items()))
        return 0
    if args[:1] == ["--show"] and len(args) == 2 and args[1] in RUNS:
        print(re.sub(r"\x1b\[[0-9;]*m", "", (REC / f"{args[1]}.txt").read_text(encoding="utf-8")), end="")
        return 0
    if args[:1] == ["--check"]:
        names = args[1:] or [n for n in RUNS if (REC / f"{n}.json").exists()] or list(RUNS)
        return 0 if all([check(n) for n in names]) else 1
    names = list(RUNS) if args == ["all"] else args
    if not names or any(n not in RUNS for n in names):
        print(__doc__)
        return 2
    return 0 if all([record(n) for n in names]) else 1


if __name__ == "__main__":
    sys.exit(main())
