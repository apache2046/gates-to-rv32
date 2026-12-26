#!/usr/bin/env python3
"""照 wrong.txt 把参考答案各改错一处，送给裁判，看它抓不抓得住。平常用 make caught-ex。

    python3 -B judge/wrong.py                     全部试一遍
    python3 -B judge/wrong.py fat__label prog__red      试这几条；写练习的名字（fat）就是它的全部
    选项 --build 目录（默认 build）   --jobs N   --list
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMP = HERE.parent


def load() -> dict[str, dict]:
    out, b = {}, None
    for n, t in enumerate((HERE / "wrong.txt").read_text(encoding="utf-8").splitlines(), 1):
        if t.startswith("== "):
            f = [x.strip() for x in t[3:].split("|")]
            if len(f) != 4 or f[0] in out:
                sys.exit(f"wrong.txt 第 {n} 行：要写成 == 名字 | 练习 | 文件 | 说明，名字不能重复")
            b = out[f[0]] = dict(ex=f[1], file=f[2], why=f[3], old=[], new=[])
        elif t[:1] in "-+" and t:
            b["old" if t[0] == "-" else "new"].append(t[1:])
        elif t and not t.startswith("#"):
            sys.exit(f"wrong.txt 第 {n} 行看不懂：{t}")
    return out


def attempt(name: str) -> tuple[bool, str]:
    b, t0 = bugs[name], time.time()
    src = COMP / b["file"]
    text, old = src.read_text(encoding="utf-8"), "\n".join(b["old"])
    if text.count(old) != 1:
        return False, f"过期    {name}：{b['file']} 里有 {text.count(old)} 处“{old.strip()[:50]}”，应当正好一处"
    where = a.build / "wrong" / name
    where.mkdir(parents=True, exist_ok=True)
    bad = where / (src.name if b["ex"] != "ps2" else "ps2_kbd.sv")
    bad.write_text(text.replace(old, "\n".join(b["new"])), encoding="utf-8")
    p = subprocess.run(["make", "-s", f"ex-{b['ex']}", f"SRC={bad.relative_to(COMP)}", f"B={where.relative_to(COMP)}", f"SW={a.build.relative_to(COMP)}"], cwd=COMP,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    said = p.stdout.decode("utf-8", "replace")
    (where / "log").write_text(said, encoding="utf-8")
    hits = [re.sub(r"^.*?FAIL  ?", "", t) for t in said.splitlines() if "FAIL" in t]
    ok = p.returncode != 0 and bool(hits)                          # 只是编译不过，不算抓住
    return ok, f"{'抓住  ' if ok else '没抓住'}  {name:<16} {time.time() - t0:4.0f} s  {b['why']}\n          裁判说：{(hits or said.strip().splitlines()[-1:] or ['（什么也没有说）'])[0][:120]}"


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("names", nargs="*")
ap.add_argument("--build", type=lambda s: Path(s).resolve(), default=COMP / "build")
ap.add_argument("--jobs", type=int, default=2)
ap.add_argument("--list", action="store_true")
a = ap.parse_args()
bugs = load()
if a.list:
    print("\n".join(f"{n:<16} {b['ex']:<7} {b['why']}" for n, b in bugs.items()))
    sys.exit(0)
names = [n for n in bugs if not a.names or n in a.names or bugs[n]["ex"] in a.names]
unknown = [n for n in a.names if n not in bugs and n not in {b["ex"] for b in bugs.values()}]
if unknown:
    sys.exit(f"wrong.txt 里没有 {'、'.join(unknown)}")
missed = 0
with ThreadPoolExecutor(a.jobs) as pool:
    for ok, line in pool.map(attempt, names):
        print(line, flush=True)
        missed += not ok
sys.exit(f"FAIL  {missed} 处改错的地方，裁判没有抓住") if missed else print(f"PASS  参考答案改错 {len(names)} 处，裁判都抓住了")
