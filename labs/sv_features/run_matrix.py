#!/usr/bin/env python3
"""语言特性支持表：features/ 里每个文件只用一种特性、自己检查结果，拿去给每个工具各跑一遍。

    python3 -B run_matrix.py                    全部跑一遍，写 matrix.json 和 matrix.txt（几分钟）
    python3 -B run_matrix.py d_inside t_queue   只跑这几个，结果打印出来，不写文件
    python3 -B run_matrix.py --group a          只跑断言那一组（组名是文件名的第一段）
    python3 -B run_matrix.py --check [名字…]    重跑，和已有的 matrix.json 比，有不同就报告并返回 1
    python3 -B run_matrix.py --show             不运行，把 matrix.json 排成表打印
    python3 -B run_matrix.py --suite 目录 --out 名字    换一套工具来跑，结果写进 名字.json 和 名字.txt，并列出和 matrix.json 不同的格子

每一格都来自一次真实的运行，有这几种结果：
    ok      编译通过，运行后自检说 PASS
    wrong   编译通过，运行后自检说 FAIL（或者根本没跑到最后）：工具收下了这段代码，却算出别的结果
    reject  工具明确报错：不认识、不支持
    crash   工具自己崩溃，或者它生成的 C++ 编译不过
    hang    超过时限还没有结束
    accept  只能说明“读得进来”：这个工具不仿真（slang、lint），或者这段代码不是电路（Yosys 读测试台）

Yosys 两列对“设计”类特性也是真跑：读入 dut，写成网表，再把网表接回同一个测试台，用 Icarus 仿真。

特性文件开头的标记：
    // @title 说明            // @kind design | sim（不写就是 sim）
    // @c 文件.c              一起编译的 C 源文件（DPI）
    // @plus +n=7             运行时的参数            // @ivflags -gspecify   只给 iverilog 的参数
    // @expect 正则           自己没法判断的特性（比如“要打印一条报告”）：输出里找到它才算 ok
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

BUILD = HERE / "build"
TOOLS = ["iverilog", "verilator", "lint", "yosys", "yosys_slang", "slang"]
HEAD = {"iverilog": "Icarus", "verilator": "Verilator", "lint": "V.lint", "yosys": "Yosys", "yosys_slang": "Y+slang",
        "slang": "slang"}
MARK = {"ok": "ok", "wrong": "WRONG", "reject": "-", "crash": "CRASH", "hang": "HANG", "accept": "读入"}
GROUPS = {"d": "设计子集", "t": "测试台：数据与过程", "p": "进程、同步与时序", "c": "类", "r": "随机与约束",
          "v": "功能覆盖率", "a": "断言", "s": "系统接口与结构"}
ENV = tool_env()
LIMIT_BUILD, LIMIT_RUN = 240, 30


# ── 运行一条命令 ─────────────────────────────────────────────────────────────

def sh(cmd: list[str], limit: int) -> tuple[int, str]:
    """返回（退出码，全部输出）。超时返回 -999，并把整组进程都停掉（Verilator 的仿真可能带着求解器子进程）。"""
    p = subprocess.Popen(cmd, cwd=HERE, env=ENV, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, start_new_session=True)
    try:
        out, _ = p.communicate(timeout=limit)
        return p.returncode, out.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, _ = p.communicate()
        return -999, out.decode("utf-8", "replace")


def judge(rc: int, out: str, expect: str = "") -> tuple[str, str]:
    """看仿真的输出，判断自检的结论。"""
    fails = [t.strip() for t in out.split("\n") if t.startswith(("FAIL", "ERROR: "))]           # Icarus 断言失败只打印 ERROR，照样往下跑
    if rc == -999:
        return "hang", fails[0] if fails else f"{LIMIT_RUN} s 没有结束"
    if expect:
        return ("ok", "") if re.search(expect, out) else ("wrong", "应当有的报告没有出现")
    if re.search(r"^PASS", out, re.M) and not fails:
        return "ok", ""
    if fails:
        return "wrong", fails[0]
    if rc < 0:
        return "crash", f"仿真程序异常退出（信号 {-rc}）"
    last = [t.strip() for t in out.split("\n") if t.strip() and not t.startswith("- ")]
    return "wrong", "没有跑到最后：" + (last[-1][:140] if last else "没有任何输出")


def first_error(out: str) -> str:
    """从编译输出里挑第一条有内容的错误信息，去掉路径。"""
    pats = [r"%Error[^:]*: (?:Internal Error.*|.*)", r".*\berror: .*", r".*\bsorry: .*", r".*ERROR: .*", r".*syntax error.*"]
    for pat in pats:
        m = re.search(pat, out)
        if m:
            t = m.group(0).strip()
            t = re.sub(r"(\S*/)?features/", "", t)
            t = re.sub(r"%Error(-\w+)?: ", "", t)
            t = re.sub(r" at /\S+/([\w.]+:\d+), see .*?above", r"（\1）", t)          # Yosys 的内部错误：只留文件名和行号
            return t[:200]
    lines = [t for t in out.split("\n") if t.strip()]
    return lines[0][:200] if lines else ""


def warnings(out: str) -> list[str]:
    """编译时的警告：Verilator 的代号，Icarus 的 sorry。"""
    codes = set(re.findall(r"%Warning-(\w+)", out))
    if re.search(r"\bsorry: ", out):
        codes.add("sorry")
    return sorted(codes)


# ── 每个工具怎么用 ───────────────────────────────────────────────────────────

def run_iverilog(f: Path, d: Path, meta: dict) -> dict:
    exe = d / "iv.vvp"
    rc, out = sh(["iverilog", "-g2012", "-I.", "-s", "tb", *meta["ivflags"], "-o", str(exe), str(f)], LIMIT_BUILD)
    if rc:
        return {"status": "crash" if rc < 0 or "Assertion failed" in out else "reject", "note": first_error(out)}
    rc2, out2 = sh(["vvp", "-n", str(exe), *meta["plus"]], LIMIT_RUN)
    st, note = judge(rc2, out2, meta["expect"])
    return {"status": st, "note": note, "warn": warnings(out)}


def verilator_flags(meta: dict) -> list[str]:
    # 少了 --coverage-user，cover property 会被整条丢掉，而且不提醒
    return ["--timing", "--assert", "--coverage-user", "-Wno-fatal", "--top-module", "tb", "-I.", *meta["vflags"]]


def run_verilator(f: Path, d: Path, meta: dict) -> dict:
    cmd = ["verilator", "--binary", "-j", "2", "-CFLAGS", "-O0", "-Mdir", str(d / "vl"), "-o", "sim"]
    rc, out = sh(cmd + verilator_flags(meta) + [str(f)] + meta["c"], LIMIT_BUILD)
    if rc:
        note = first_error(out)
        cpp = re.search(r"\.(?:cpp|h):\d+:\d+: (?:fatal )?error: (.*)", out)
        if cpp:
            note = "生成的 C++ 编译不过：" + cpp.group(1)[:140]
        bad = cpp or "Internal Error" in out or rc < 0
        return {"status": "crash" if bad else "reject", "note": note, "warn": warnings(out)}
    rc2, out2 = sh([str(d / "vl" / "sim"), f"+verilator+coverage+file+{d}/cov.dat", *meta["plus"]], LIMIT_RUN)
    st, note = judge(rc2, out2, meta["expect"])
    return {"status": st, "note": note, "warn": warnings(out)}


def run_lint(f: Path, d: Path, meta: dict) -> dict:
    rc, out = sh(["verilator", "--lint-only", *verilator_flags(meta), str(f)], LIMIT_BUILD)
    if rc:
        return {"status": "crash" if "Internal Error" in out or rc < 0 else "reject", "note": first_error(out)}
    return {"status": "accept", "note": "", "warn": warnings(out)}


def yosys_common(read: str, f: Path, d: Path, meta: dict, tag: str) -> dict:
    top = "dut" if meta["kind"] == "design" else "tb"
    net = d / f"{tag}.v"
    script = f"{read}; hierarchy -check -top {top}; proc; flatten; opt_clean; write_verilog -noattr {net}"
    rc, out = sh(["yosys", "-q", "-p", script], LIMIT_BUILD)
    if rc:
        return {"status": "crash" if rc < 0 else "reject", "note": first_error(out)}
    if meta["kind"] != "design":
        return {"status": "accept", "note": ""}
    exe = d / f"{tag}.vvp"
    rc, out = sh(["iverilog", "-g2012", "-I.", "-DONLY_TB", "-s", "tb", "-o", str(exe), str(f), str(net)], LIMIT_BUILD)
    if rc:
        return {"status": "wrong", "note": "网表接不回测试台：" + first_error(out)}
    rc2, out2 = sh(["vvp", "-n", str(exe)], LIMIT_RUN)
    st, note = judge(rc2, out2)
    return {"status": st, "note": note}


def run_yosys(f: Path, d: Path, meta: dict) -> dict:
    only = "-DONLY_DUT" if meta["kind"] == "design" else ""
    return yosys_common(f"read_verilog -sv -I. {only} {f}", f, d, meta, "ys")


def run_yosys_slang(f: Path, d: Path, meta: dict) -> dict:
    top = "dut -DONLY_DUT" if meta["kind"] == "design" else "tb"
    return yosys_common(f"read_slang -I. --timescale 1ns/1ns --top {top} {f}", f, d, meta, "yss")


def run_slang(f: Path, d: Path, meta: dict) -> dict:
    rc, out = sh(["slang", "-I.", "--timescale", "1ns/1ns", "--top", "tb", str(f)], LIMIT_BUILD)
    if rc:
        return {"status": "crash" if rc < 0 else "reject", "note": first_error(out)}
    return {"status": "accept", "note": "", "warn": sorted(set(re.findall(r"\[-W([\w-]+)\]", out)))}


RUN = {"iverilog": run_iverilog, "verilator": run_verilator, "lint": run_lint, "yosys": run_yosys,
       "yosys_slang": run_yosys_slang, "slang": run_slang}


# ── 特性文件 ─────────────────────────────────────────────────────────────────

def read_meta(f: Path) -> dict:
    """文件开头的 // @名字 值"""
    tag = dict(re.findall(r"^// @(\w+) +(.*?) *$", f.read_text(encoding="utf-8"), re.M))
    return {"id": f.stem, "group": f.stem.split("_")[0], "title": tag.get("title", f.stem), "kind": tag.get("kind", "sim"),
            "c": [str(f.parent.relative_to(HERE) / x) for x in tag.get("c", "").split()],
            "vflags": tag.get("vflags", "").split(), "ivflags": tag.get("ivflags", "").split(),
            "plus": tag.get("plus", "").split(), "expect": tag.get("expect", "")}


def one(f: Path, tools: list[str]) -> dict:
    meta = read_meta(f)
    d = BUILD / f.stem
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True, exist_ok=True)
    rel = f.relative_to(HERE)
    res = {}
    for t in tools:
        t0 = time.time()
        r = RUN[t](rel, d.relative_to(HERE), meta)
        r["seconds"] = round(time.time() - t0, 2)
        res[t] = {k: v for k, v in r.items() if v not in ("", [])}
    return {"id": meta["id"], "group": meta["group"], "kind": meta["kind"], "title": meta["title"], "results": res}


def versions() -> dict:
    def first(cmd: list[str], pat: str = r".+") -> str:
        m = re.search(pat, sh(cmd, 30)[1])
        return m.group(0).strip() if m else "?"
    return {"iverilog": first(["iverilog", "-V"], r"Icarus Verilog version .*"),
            "verilator": first(["verilator", "--version"]),
            "yosys": first(["yosys", "-V"], r"Yosys \S+ \(git sha1 \w+") + ")",
            "slang": first(["slang", "--version"]),
            "z3": first(["z3", "--version"]),
            "host": f"{platform.system()} {platform.machine()}"}


# ── 输出 ─────────────────────────────────────────────────────────────────────

def width(s: str) -> int:
    return sum(2 if ord(c) > 0x2E7F else 1 for c in s)


def pad(s: str, n: int) -> str:
    return s + " " * max(0, n - width(s))


def line(r: dict) -> str:
    return pad(r["id"], 20) + "".join(pad(MARK[r["results"][t]["status"]] if t in r["results"] else "", 11)
                                      for t in TOOLS) + r["title"]


def reasons(rows: list[dict]) -> list[str]:
    out = []
    for r in rows:
        for t in TOOLS:
            if r["kind"] == "sim" and t.startswith("yosys"):      # 综合工具读不懂测试台很正常，不逐条列原因
                continue
            x = r["results"].get(t, {})
            if x.get("status") in ("wrong", "crash", "hang", "reject"):
                # 算错的格子再说明一件要紧的事：编译时有没有给过警告
                hint = ("（编译时有警告 " + " ".join(x["warn"]) + "）" if x.get("warn") else "（没有任何警告）") \
                    if x["status"] == "wrong" and t in ("iverilog", "verilator") else ""
                out.append(f"  {pad(r['id'], 20)}{pad(HEAD[t], 10)}{pad(MARK[x['status']], 7)}{x.get('note', '')}{hint}")
    return out


def table(data: dict) -> str:
    rows = data["features"]
    out = ["SystemVerilog 特性 × 开源工具：每一格都来自一次真实的运行（run_matrix.py 生成，不要手改）", ""]
    out += [f"  {k:<10} {v}" for k, v in data["tools"].items()] + [f"  日期       {data['date']}", ""]
    out += ["  ok = 运行后自检通过    WRONG = 收下了代码，结果不对    - = 明确报错，不支持",
            "  CRASH = 工具自己崩溃或生成的 C++ 编译不过    HANG = 不结束    读入 = 只说明读得进来，没有运行", ""]
    head = pad("", 20) + "".join(pad(HEAD[t], 11) for t in TOOLS) + "特性"
    for g, name in GROUPS.items():
        part = [r for r in rows if r["group"] == g]
        if part:
            out += [f"── {name}（{len(part)} 项）" + "─" * 60, head] + [line(r) for r in part]
            out += ["  断言的细账（同一个运算符，哪些写法对、哪些写法错）见 sva_forms.txt", ""] if g == "a" else [""]
    out.append("── 合计 " + "─" * 62)
    for kind, text in (("design", "设计类"), ("sim", "测试台类")):
        part = [r for r in rows if r["kind"] == kind]
        for t in TOOLS if part else []:
            n = {}
            for r in part:
                s = r["results"].get(t, {}).get("status")
                n[s] = n.get(s, 0) + 1
            out.append(f"  {pad(text, 8)} {len(part):>3} 项  {pad(HEAD[t], 10)}" +
                       "  ".join(f"{MARK[s]} {n[s]}" for s in MARK if s in n))
        out.append("")
    out.append("── 不是 ok / 读入 的格子，各说一句原因（Yosys 读测试台的不列）" + "─" * 16)
    return "\n".join(out + reasons(rows)) + "\n"


def differences(rows: list[dict], old_rows: list[dict], tools: list[str]) -> list[str]:
    old = {r["id"]: r for r in old_rows}
    out = []
    for r in rows:
        for t in tools:
            was = old.get(r["id"], {}).get("results", {}).get(t, {}).get("status")
            now = r["results"][t]["status"]
            if was != now:
                out.append(f"{pad(r['id'], 20)}{pad(HEAD[t], 10)}{was} → {now}  {r['results'][t].get('note', '')}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--group", default="")
    ap.add_argument("--tools", default=",".join(TOOLS))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("-j", type=int, default=4)
    ap.add_argument("--suite", default="")
    ap.add_argument("--out", default="matrix")
    a = ap.parse_args()
    store = HERE / "matrix.json"
    if a.suite:
        if a.out == "matrix":
            sys.exit("换一套工具跑的时候，要用 --out 给结果另起一个名字，免得盖掉 matrix.json")
        ENV["PATH"] = str(Path(a.suite).resolve() / "bin") + os.pathsep + ENV["PATH"]
    if a.show:
        print(table(json.loads(store.read_text(encoding="utf-8"))))
        return 0
    files = sorted((HERE / "features").glob("*.sv"), key=lambda p: (list(GROUPS).index(p.stem.split("_")[0]), p.stem))
    if a.group:
        files = [f for f in files if f.stem.split("_")[0] in a.group.split(",")]
    if a.names:
        files = [f for f in files if f.stem in a.names]
    tools = [t for t in TOOLS if t in a.tools.split(",")]
    t0 = time.time()
    with cf.ThreadPoolExecutor(a.j) as pool:
        rows = list(pool.map(lambda f: one(f, tools), files))
    if (a.group or a.names or len(tools) < len(TOOLS)) and not a.check:       # 只跑一部分：打印，不写文件
        print(pad("", 20) + "".join(pad(HEAD[t], 11) for t in TOOLS))
        print("\n".join([line(r) for r in rows] + reasons(rows)))
        return 0
    data = {"date": datetime.date.today().isoformat(), "tools": versions(), "seconds": round(time.time() - t0, 1),
            "features": rows}
    diff = []
    if a.check or a.suite:
        diff = differences(rows, json.loads(store.read_text(encoding="utf-8"))["features"], tools)
    if a.check:
        print("\n".join(diff) + f"\nFAIL  {len(diff)} 格和 matrix.json 不同" if diff
              else f"PASS  {len(rows)} 项特性 × {len(tools)} 个工具，和 matrix.json 完全一致")
        return 1 if diff else 0
    (HERE / f"{a.out}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (HERE / f"{a.out}.txt").write_text(table(data), encoding="utf-8")
    print("\n".join(diff) + f"\n{len(diff)} 格和 matrix.json 不同" if a.suite else table(data))
    print(f"{len(rows)} 项特性 × {len(tools)} 个工具，用时 {data['seconds']} s；写了 {a.out}.json 和 {a.out}.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
