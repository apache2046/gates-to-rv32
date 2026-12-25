#!/usr/bin/env python3
"""检查你的练习，并把结果记到网页上。

    python3 tools/grade.py                    看进度：哪些练习过了，哪些还没做
    python3 tools/grade.py fsm                检查 fsm 这一章的全部练习
    python3 tools/grade.py fsm det110         只检查一道，不通过时打印测试台说了什么
    make grade-det110                         在实验目录里做同一件事（make grade 检查这个目录的全部练习）
    python3 tools/grade.py --all              把全部练习重新检查一遍
    python3 tools/grade.py --reset fsm det110 把这道练习的骨架恢复成最初的样子（你写的那份另存为 .mine）
    python3 tools/grade.py --selftest [章]    作者用：骨架必须不通过，参考答案必须通过

练习的骨架在各章实验目录的 ex/ 里，你改的就是那里的文件。检查时实际运行的是 make ex-名字。
结果写进 book/progress.js，刷新网页就能看到“已通过”。
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import ROOT, tool_env  # noqa: E402

LIST = ROOT / "tools" / "exercises.json"         # 构建网页时生成的练习清单
PRISTINE = ROOT / "tools" / "ex_orig.json"       # 全部骨架的原文，--reset 用
OUT = ROOT / "book" / "progress.js"
PREFIX = "window.LAB_PROGRESS="


def load_progress() -> dict[str, str]:
    try:
        return json.loads(OUT.read_text(encoding="utf-8")[len(PREFIX):].rstrip(";\n"))
    except (OSError, ValueError):
        return {}


def save_progress(p: dict[str, str]) -> None:
    if os.environ.get("COURSE_BOOK"):          # 构建网页时顺带运行的，不算你的成绩
        return
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(PREFIX + json.dumps(p, ensure_ascii=False, sort_keys=True) + ";\n", encoding="utf-8")


def run_ex(ex: dict, sol: bool = False) -> tuple[bool, str, float]:
    t0 = time.time()
    cmd = ["make", "-s", f"ex-{ex['name']}"] + (["SOL=1"] if sol else [])
    try:
        r = subprocess.run(cmd, cwd=ROOT / ex["dir"], env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
        out, rc = r.stdout.decode("utf-8", "replace"), r.returncode
    except subprocess.TimeoutExpired as e:
        out, rc = (e.stdout or b"").decode("utf-8", "replace") + "\n（15 分钟还没跑完，已停止：电路里是不是有停不下来的地方？）", 1
    # 退出码为 0 还不够：测试台必须真的打印出 PASS，免得一个空的测试台也算通过
    ok = rc == 0 and "PASS" in out and "FAIL" not in out
    return ok, out.replace(str(ROOT) + "/", ""), time.time() - t0


def tail(text: str, n: int = 14) -> str:
    lines = [t for t in text.rstrip().split("\n") if t.strip() and not t.startswith("make")]
    return "\n".join("      " + t for t in lines[-n:])


def show_progress(exs: list[dict], prog: dict[str, str]) -> None:
    by: dict[str, list[dict]] = {}
    for e in exs:
        by.setdefault(e["ch"], []).append(e)
    done = 0
    for ch, es in by.items():
        marks = "".join("●" if prog.get(f"{ch}/{e['name']}") == "ok" else "○" for e in es)
        n = marks.count("●")
        done += n
        print(f"  {ch:<12} {marks:<12} {n}/{len(es)}" + ("" if n == len(es) else "   还差：" + "、".join(e["name"] for e in es if prog.get(f"{ch}/{e['name']}") != "ok")))
    print(f"\n共 {len(exs)} 道能自动检查的练习，已通过 {done} 道。检查一道：python3 tools/grade.py 章 名字")


def pick(exs: list[dict], args: list[str]) -> list[dict]:
    if not args:
        return exs
    ch = args[0]
    if ch not in {e["ch"] for e in exs}:
        hit = [e["ch"] for e in exs if e["name"] == ch]
        if hit:
            sys.exit(f"“{ch}”是练习的名字，前面还要写章：python3 tools/grade.py {hit[0]} {ch}")
        sys.exit(f"没有“{ch}”这一章的练习。有练习的章：{' '.join(dict.fromkeys(e['ch'] for e in exs))}")
    chosen = [e for e in exs if e["ch"] == ch and (len(args) < 2 or e["name"] in args[1:])]
    missing = [a for a in args[1:] if a not in {e["name"] for e in chosen}]
    if missing:
        sys.exit(f"{ch} 里没有这些练习：{' '.join(missing)}。有：{' '.join(e['name'] for e in exs if e['ch'] == ch)}")
    return chosen


def pick_here(exs: list[dict], folder: str, names: list[str]) -> list[dict]:
    """--dir：从某个实验目录里交作业，只写练习的名字。"""
    try:
        here = str(Path(folder).resolve().relative_to(ROOT))
    except ValueError:
        sys.exit(f"{folder} 不在课程目录里")
    mine = [e for e in exs if e["dir"] == here]
    if not mine:
        sys.exit(f"{here} 里没有能自动检查的练习")
    missing = [n for n in names if n not in {e["name"] for e in mine}]
    if missing:
        sys.exit(f"{here} 里没有这些练习：{' '.join(missing)}。有：{' '.join(e['name'] for e in mine)}")
    return [e for e in mine if not names or e["name"] in names]


def reset(exs: list[dict]) -> int:
    if not PRISTINE.exists():
        sys.exit("找不到骨架的备份 tools/ex_orig.json")
    orig = json.loads(PRISTINE.read_text(encoding="utf-8"))
    n = 0
    for e in exs:
        for rel, text in orig.get(f"{e['ch']}/{e['name']}", {}).items():
            p = ROOT / rel
            if p.exists() and p.read_text(encoding="utf-8") != text:
                mine = p.with_name(p.name + ".mine")
                shutil.copyfile(p, mine)
                p.write_text(text, encoding="utf-8")
                print(f"  已恢复 {rel}，你写的那份在 {mine.relative_to(ROOT)}")
                n += 1
    print("骨架本来就没有改过。" if not n else f"共恢复 {n} 个文件。")
    return 0


def skeleton_files(e: dict) -> list[Path]:
    """一道练习的骨架文件：ex/<名字>.* 以及 ex/<名字>/ 下的全部文件，不含测试台。"""
    d = ROOT / e["dir"] / "ex"
    out = [p for p in sorted(d.glob(e["name"] + ".*")) if p.is_file() and p.suffix not in (".mine", ".orig")]
    if (d / e["name"]).is_dir():
        out += [p for p in sorted((d / e["name"]).rglob("*")) if p.is_file() and "build" not in p.parts]
    return out


def selftest(exs: list[dict]) -> int:
    bad, fresh = 0, {}
    for e in exs:
        files = skeleton_files(e)
        ok_sk, out_sk, t1 = run_ex(e)
        ok_sol, out_sol, t2 = run_ex(e, sol=True)
        why = []
        if not files:
            why.append(f"{e['dir']}/ex/ 里没有 {e['name']} 的骨架")
        if ok_sk:
            why.append("骨架居然通过了测试")
        elif "syntax error" in out_sk or "No such file" in out_sk or "No rule to make" in out_sk:
            why.append("骨架连编译都过不了（应当能编译、但测试不通过）：\n" + tail(out_sk, 6))
        if not ok_sol:
            why.append("参考答案没有通过：\n" + tail(out_sol, 10))
        print(f"{'FAIL' if why else 'PASS'}  {e['ch']}/{e['name']:<14} 骨架 {t1:4.1f}s  答案 {t2:4.1f}s" + "".join("\n      " + w for w in why), flush=True)
        bad += bool(why)
        if not why:
            fresh[f"{e['ch']}/{e['name']}"] = {str(p.relative_to(ROOT)): p.read_text(encoding="utf-8") for p in files}
    lock = ROOT / "build" / "locks" / "ex_orig.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    with open(lock, "w") as f:                 # 几章可能同时自检：排队合并，不互相覆盖
        fcntl.flock(f, fcntl.LOCK_EX)
        orig = json.loads(PRISTINE.read_text(encoding="utf-8")) if PRISTINE.exists() else {}
        orig.update(fresh)
        tmp = PRISTINE.with_suffix(".tmp")
        tmp.write_text(json.dumps(orig, ensure_ascii=False, indent=0, sort_keys=True) + "\n", encoding="utf-8")
        tmp.replace(PRISTINE)
    print(f"\n{'FAIL' if bad else 'PASS'}：{len(exs)} 道练习，{bad} 道有问题（骨架原文已存进 tools/ex_orig.json）")
    return 1 if bad else 0


def main() -> int:
    args = sys.argv[1:]
    if "-h" in args or "--help" in args:
        print(__doc__)
        return 0
    if not LIST.exists():
        sys.exit("找不到练习清单 tools/exercises.json")
    exs = json.loads(LIST.read_text(encoding="utf-8"))
    folder = ""
    if "--dir" in args:
        i = args.index("--dir")
        folder, args = args[i + 1], args[:i] + args[i + 2:]
    flags, rest = [a for a in args if a.startswith("--")], [a for a in args if not a.startswith("--")]
    if "--selftest" in flags:                      # 可以一次写几章，也可以是“章 练习 练习 …”
        chapters = {e["ch"] for e in exs}
        return selftest([e for e in exs if e["ch"] in rest] if len(rest) > 1 and set(rest) <= chapters else pick(exs, rest))
    if "--reset" in flags:
        if not rest:
            sys.exit("要恢复哪一道？例如 python3 tools/grade.py --reset fsm det110")
        return reset(pick_here(exs, folder, rest) if folder else pick(exs, rest))
    prog = load_progress()
    if not rest and "--all" not in flags and not folder:
        show_progress(exs, prog)
        return 0
    chosen, bad = pick_here(exs, folder, rest) if folder else pick(exs, rest), 0
    orig = json.loads(PRISTINE.read_text(encoding="utf-8")) if PRISTINE.exists() else {}
    for e in chosen:
        key = f"{e['ch']}/{e['name']}"
        now = {str(p.relative_to(ROOT)): hashlib.sha1(p.read_bytes()).hexdigest() for p in skeleton_files(e)}
        was = {k: hashlib.sha1(v.encode()).hexdigest() for k, v in orig.get(key, {}).items()}
        ok, out, secs = run_ex(e)
        prog[key] = "ok" if ok else "bad"
        print(f"{'PASS' if ok else 'FAIL'}  练习 {e['no']} {e['title']}（{e['name']}，{secs:.1f} s）", flush=True)
        if not ok:
            bad += 1
            if now and now == was:
                print(f"      骨架还没有动过：先打开 {next(iter(now))}")
            elif len(chosen) == 1:
                print(tail(out))
                print(f"      提示在网页练习 {e['no']} 里，可以一层一层展开。完整输出：make -C {e['dir']} ex-{e['name']}")
    save_progress(prog)
    if len(chosen) > 1:
        print(f"\n{len(chosen) - bad} 道通过，{bad} 道还没通过。看某一道的细节：{'make grade-名字' if folder else 'python3 tools/grade.py ' + chosen[0]['ch'] + ' 名字'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
