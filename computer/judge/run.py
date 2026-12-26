#!/usr/bin/env python3
"""把练习交给裁判 judge.cpp：编译整台机器，两种芯片各跑一遍，最后打印一行 PASS 或者 FAIL。平常用 make ex-名字。

    run.py --out build prog build/ex_prog.bin                 反应计时器：把机器码敲进去
    run.py --out build words build/ex_prog.bin                只打印要敲的几行 w 命令
    run.py --out build follow build/ex_follow.img             游戏
    run.py --out build kbd ex/ps2/ps2_kbd.sv                  换上你写的键盘接收器，开机
    run.py --out build card build/ex_card.img build/fat.img   从存储卡装程序
    run.py --out build status ex/status/vga_text.sv           状态行：先单独查，再放进整台机器里看
"""
from __future__ import annotations

import argparse
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMP, ROOT = HERE.parent, HERE.parents[1]
sys.path.insert(0, str(HERE))
from machine import build, verilate  # noqa: E402


def words(binary: Path) -> list[str]:
    data = binary.read_bytes()
    data += bytes(-len(data) % 4)
    return [f"{w:08x}" for w in struct.unpack(f"<{len(data) // 4}I", data)]


def lines(w: list[str], at: int = 0x80010000) -> str:
    return "\n".join(f"w {at + 4 * i:x} " + " ".join(w[i:i + 4]) for i in range(0, len(w), 4))


def play(kind: str, task: list[str], swaps=(), tag: str = "") -> tuple[int, str]:
    """编译变体 kind 的机器，让裁判坐到它面前。"""
    exe = build(kind, "judge.cpp", swaps=swaps, out=a.out if swaps else a.sw, tag=tag)      # 没有换零件的机器只编译一次，大家共用
    p = subprocess.run([str(exe), *task, "--flash", str(a.sw / "flash.bin")], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode("utf-8", "replace").replace(str(ROOT) + "/", "")


def verdict(name: str, results: list[tuple[int, str]], good: str) -> int:
    for _, text in results:
        print(text, end="" if text.endswith("\n") else "\n")
    if any(rc for rc, _ in results):
        if not any("FAIL" in t for _, t in results):
            print("FAIL  仿真没有正常结束")
        return 1
    print(f"PASS  {name}：{good}")
    return 0


def both(jobs) -> list[tuple[int, str]]:
    with ThreadPoolExecutor(2) as ex:
        return list(ex.map(lambda j: j(), jobs))


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("task")
ap.add_argument("files", nargs="*", type=lambda s: Path(s).resolve())
ap.add_argument("--out", type=lambda s: Path(s).resolve(), default=COMP / "build")
ap.add_argument("--sw", type=lambda s: Path(s).resolve(), default=None, help="flash.bin 在哪里，不写就在 --out 里")
a = ap.parse_args()
a.sw = a.sw or a.out

if a.task in ("prog", "words"):
    w = words(a.files[0])
    if a.task == "words":
        print(lines(w) + "\ng 80010000")
        sys.exit(0)
    (a.out / "ex_prog.words").write_text(" ".join(w) + "\n", encoding="utf-8")
    task = ["prog", "--words", str(a.out / "ex_prog.words")]
    sys.exit(verdict("prog", both([lambda: play("f", task), lambda: play("c", task)]), "同样的几个字，在两种芯片上都量得准"))

if a.task == "follow":
    task = ["follow", "--image", str(a.files[0])]
    sys.exit(verdict("follow", both([lambda: play("f", task), lambda: play("c", [*task, "--short"])]), "两种芯片上都玩得起来，次序是随机的"))

if a.task == "kbd":
    sys.exit(verdict("ps2", [play("f", ["kbd"], [a.files[0]], "kbd")], "单独查过了，放进机器里也能用"))

if a.task == "card":
    task = ["card", "--image", str(a.files[0]), "--sd", str(a.files[1])]
    sys.exit(verdict("fat", both([lambda: play("f", task), lambda: play("c", task)]), "随机的卡都读得对，两种芯片都能从卡里装程序"))

if a.task == "status":
    mine = a.files[0]
    rtl = COMP / "rtl"
    unit = verilate("status_line", [mine], HERE / "status_tb.cpp", a.out / "judge/status_unit", ["-GCLK_HZ=1000"], "", [])
    p = subprocess.run([str(unit)], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    print(p.stdout, end="")
    if p.returncode:
        sys.exit(1)
    subprocess.run([sys.executable, "-B", str(HERE / "plumb.py"), "-o", str(a.out / "plumbed")], check=True)
    swaps = [mine, *(a.out / "plumbed" / f"{n}.sv" for n in ("ps2_kbd", "g1_soc", "term"))]

    def one(kind):
        ref = a.sw / f"judge/plain_{kind}.raw"                     # 原来的机器在同样几个时刻的画面，只做一次
        old = build(kind, "judge.cpp", out=a.sw)
        stamp = ref.with_suffix(".stamp")
        if not ref.exists() or not stamp.exists() or stamp.read_text() != (old.parent / "stamp").read_text():
            subprocess.run([str(old), "status", "--save", str(ref), "--flash", str(a.sw / "flash.bin")], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
            stamp.write_text((old.parent / "stamp").read_text())
        return play(kind, ["status", "--ref", str(ref)], swaps, "status")
    sys.exit(verdict("status", both([lambda: one("f"), lambda: one("c")]), "状态行在两种芯片上都对"))

sys.exit(__doc__)
