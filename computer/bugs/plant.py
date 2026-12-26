#!/usr/bin/env python3
"""照 bugs.txt 故意改错一处，看测试台抓不抓得住。平常用 make bug-名字、make caught。

    python3 -B bugs/plant.py                      打印全部名字和说明
    python3 -B bugs/plant.py qspi_mem__hold …     试这几条
    python3 -B bugs/plant.py all                  全部试一遍，三个一起跑；整块板的除外，那些慢
    python3 -B bugs/plant.py board                整块板的：线接错了
    选项 --build 目录（默认 build）   --jobs N
没有抓住的，或者 bugs.txt 里写的“原来的这一段”在文件里找不到（源文件改过了），都算失败。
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
    bugs: dict[str, dict] = {}
    b = None
    for n, t in enumerate((HERE / "bugs.txt").read_text(encoding="utf-8").splitlines(), 1):
        if t.startswith("== "):
            f = [x.strip() for x in t[3:].split("|")]
            if len(f) != 4 or f[0] in bugs:
                sys.exit(f"bugs.txt 第 {n} 行：要写成 == 名字 | 用什么抓 | 文件 | 说明，名字不能重复")
            b = bugs[f[0]] = dict(how=[x.strip() for x in f[1].split(" + ")], file=f[2], why=f[3], old=[], new=[])
        elif t[:1] == "-":
            b["old"].append(t[1:])
        elif t[:1] == "+":
            b["new"].append(t[1:])
        elif t and not t.startswith("#"):
            sys.exit(f"bugs.txt 第 {n} 行看不懂：{t}")
    return bugs


def plant(name: str, b: dict, build: Path) -> Path:
    text = (COMP / b["file"]).read_text(encoding="utf-8")
    for old, new in zip(b["old"], b["new"]):
        if text.count(old) != 1:
            raise SystemExit(f"{name}：{b['file']} 里有 {text.count(old)} 处“{old}”，应当正好一处")
        text = text.replace(old, new)
    out = build / "bugs" / name / f"{name}.sv"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    return out


def attempt(job) -> tuple[bool, str]:
    name, how, dut = job
    t = time.time()
    where = dut.parent / re.sub(r"\W+", "_", how)
    folders = [f"DUT={dut.relative_to(COMP)}", f"B={where.relative_to(COMP)}", f"SW={a.build.resolve().relative_to(COMP)}"]
    p = subprocess.run(["make", "-s", *how.split(), *folders], cwd=COMP, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = p.stdout.decode("utf-8", "replace")
    (where / "bug.log").write_text(text, encoding="utf-8")
    spoken = [x.strip() for x in text.splitlines() if x.strip()]
    said = ([x for x in spoken if "FAIL" in x] or [x for x in spoken if re.search(r"rror|不成立", x)]
            or spoken[-1:] or ["（什么也没有说）"])
    ok = p.returncode != 0 and ("FAIL" in text or "不成立" in text)          # 只是编译不过，不算抓住
    return ok, f"{'抓住  ' if ok else '没抓住'}  {name:<20} {how:<26} {time.time() - t:4.0f} s  {re.sub(r'^.*?FAIL  ?', '', said[0])[:110]}"


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("names", nargs="*")
ap.add_argument("--build", type=Path, default=COMP / "build")
ap.add_argument("--jobs", type=int, default=3)
a = ap.parse_args()
bugs = load()
if not a.names:
    for name, b in bugs.items():
        print(f"{name:<20} {' + '.join(b['how']):<26} {b['why']}")
    sys.exit(0)
slow = [n for n, b in bugs.items() if b["how"][0].startswith("board")]
names = [n for n in bugs if n not in slow] if a.names == ["all"] else slow if a.names == ["board"] else a.names
for n in names:
    if n not in bugs:
        sys.exit(f"bugs.txt 里没有 {n}")
jobs = [(n, how, plant(n, bugs[n], a.build.resolve())) for n in names for how in bugs[n]["how"]]
missed = 0
with ThreadPoolExecutor(a.jobs) as ex:
    for ok, line in ex.map(attempt, jobs):
        print(line, flush=True)
        missed += not ok
if missed:
    sys.exit(f"FAIL  {missed} 处写错的地方没有抓住")
print(f"PASS  {len(names)} 处写错的地方，{len(jobs)} 次都抓住了")
