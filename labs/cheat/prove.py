#!/usr/bin/env python3
"""形式验证的例子，逐个交给 sby。make prove、make tricks 调用它。

    python3 -B prove.py stream            三种零件 × 三个任务；再换上写错的，必须找到反例
    python3 -B prove.py arb               仲裁器，同样的办法
    python3 -B prove.py tricks            归纳的几种手法：加之前、加之后各得到什么
    后面加 --json 打印成 JSON；加名字只做那几个，例如 python3 -B prove.py stream skid
"""
from __future__ import annotations

import json
import re
import shutil
import sys

from sim import B, HERE, pool, sh

W = B / "prove"
STREAM = (HERE / "formal" / "stream.sby").read_text(encoding="utf-8")
# DUT → 里面最多装几个。只有 fifo 自己有 DEPTH 这个参数
DEPTH = {"hs_reg": 1, "skid": 2, "fifo": 4}


def run(name: str, text: str, tasks: list[str]) -> dict[str, dict]:
    """写一份 .sby，跑其中的几个任务，从日志里取：结论、走到第几步、求解器花了多久、哪一条断言。"""
    W.mkdir(parents=True, exist_ok=True)
    f = W / f"{name}.sby"
    f.write_text(text, encoding="utf-8")
    out = {}
    for t in tasks:
        d = W / f"{name}_{t}" if t else W / name
        shutil.rmtree(d, ignore_errors=True)
        sh(["sby", "-f", "--prefix", W / name, f, *([t] if t else [])], timeout=600)
        log = (d / "logfile.txt").read_text(encoding="utf-8", errors="replace") if (d / "logfile.txt").exists() else ""
        done = re.search(r"DONE \((\w+), rc=\d+\)", log)
        steps = re.findall(r"(?:Checking assertions in step|Trying induction in step|Checking cover reachability in step) (\d+)", log)
        bad = re.search(r"failed assertion \S+ at (\S+?):(\d+)", log) or re.search(r"Assert failed in \S+: (\S+?):(\d+)", log)
        line = ""
        if bad and (HERE / "formal" / bad[1]).exists():
            line = (HERE / "formal" / bad[1]).read_text(encoding="utf-8").split("\n")[int(bad[2]) - 1].split("//")[0].strip()
        at = re.search(r"counterexample trace.*?\n.*?at \S+ step (\d+)|failed assertion \S+ at \S+ (?:in )?step (\d+)", log, re.S)
        secs = re.search(r"Elapsed clock time \[H:MM:SS \(secs\)\]: \S+ \((\d+)\)", log)
        out[t] = {"got": done[1] if done else "ERROR", "step": int(next((g for g in at.groups() if g), 0)) if at else (int(steps[-1]) if steps else None),
                  "secs": int(secs[1]) if secs else None, "line": line, "unreached": len(re.findall(r"unreached cover statement", log)),
                  "error": "" if done and done[1] != "ERROR" else log[-600:]}
    return out


def stream_sby(dut: str, path: str) -> str:
    t = STREAM.replace("-DDUT=fifo fifo.sv", f"-DDUT={dut} {path.split('/')[-1]}").replace("\nrtl/fifo.sv", f"\n{path}")
    who = "fifo fv_stream" if dut == "fifo" else "fv_stream"
    t = re.sub(r"chparam -set DEPTH 4 fifo fv_stream", f"chparam -set DEPTH {DEPTH[dut]} {who}", t)
    return t.replace("\nformal/", f"\n{HERE}/formal/").replace(f"\n{path}", f"\n{HERE}/{path}")


ARB = """[tasks]
bmc
prove
cover

[options]
bmc:   mode bmc
bmc:   depth 12
prove: mode prove
cover: mode cover

[engines]
bmc:   smtbmc bitwuzla
prove: abc pdr
cover: smtbmc bitwuzla

[script]
read_verilog -sv -formal FILE fv_arb.sv
prep -top fv_arb

[files]
HERE/PATH
HERE/formal/fv_arb.sv
"""


def trick(name: str, mode: str, depth: int, engine: str = "smtbmc bitwuzla", fix: bool = False, script: str = "", files: tuple[str, ...] = ()) -> str:
    names = [f.split("/")[-1] for f in files] + [f"trick_{name}.sv"]
    return "\n".join(["[options]", f"mode {mode}", f"depth {depth}", "", "[engines]", engine, "", "[script]",
                      f"read_verilog -sv -formal {'-DFIX ' if fix else ''}{' '.join(names)}", *([script] if script else []), f"prep -top trick_{name}", "",
                      "[files]", *(f"{HERE}/{f}" for f in files), f"{HERE}/formal/trick_{name}.sv", ""])


# 每个手法：（没有它, 加上它）两份 .sby，以及各应得到什么
TRICKS = {
    "reset": (("bmc", 15, {}), ("bmc", 15, {"fix": True}), ("FAIL", "PASS")),
    "invariant": (("prove", 5, {}), ("prove", 5, {"fix": True}), ("UNKNOWN", "PASS")),
    "engine": (("prove", 5, {}), ("prove", 5, {"engine": "abc pdr"}), ("UNKNOWN", "PASS")),
    "depth": (("prove", 2, {}), ("prove", 5, {}), ("UNKNOWN", "PASS")),
    "pick": (("prove", 3, {"files": ("rtl/regfile.sv",)}), ("prove", 3, {"fix": True, "files": ("rtl/regfile.sv",)}), ("UNKNOWN", "PASS")),
    "shrink": (("bmc", 20, {}), ("bmc", 20, {"script": "chparam -set MAX 5 trick_shrink"}), ("PASS", "FAIL")),
    "assume": (("prove", 12, {}), ("cover", 20, {}), ("PASS", "FAIL")),
}
FILE_OF = {"engine": "invariant"}                   # engine 和 invariant 用同一个文件


def tricks(only: list[str]) -> dict[str, dict]:
    jobs = [(n, k) for n in TRICKS if not only or n in only for k in (0, 1)]

    def one(job):
        n, k = job
        mode, depth, kw = TRICKS[n][k]
        r = run(f"t_{n}_{k}", trick(FILE_OF.get(n, n), mode, depth, **kw), [""])[""]
        return {**r, "mode": mode, "depth": depth, "want": TRICKS[n][2][k]}
    res = dict(zip(jobs, pool(one, jobs)))
    return {n: {"before": res[n, 0], "after": res[n, 1]} for n in TRICKS if (n, 0) in res}


def main(argv: list[str]) -> int:
    what = argv[0] if argv else ""
    quiet = "--json" in argv or "--brief" in argv
    only = [a for a in argv[1:] if not a.startswith("-")]
    if what in ("stream", "arb"):
        good = [(d, f"rtl/{d}.sv") for d in (DEPTH if what == "stream" else ["arb_rr"]) if not only or d in only]
        broken = [(d, f"bugs/{b}.sv") for d, b in (("skid", "skid_forgets_spare"), ("fifo", "fifo_ignores_full"), ("fifo", "fifo_rptr_ignores_empty"), ("arb_rr", "arb_rr_mask_only_winner"))
                  if (d in DEPTH) == (what == "stream") and (not only or d in only)]

        def one(job):
            dut, path, tasks = job
            text = stream_sby(dut, path) if what == "stream" else ARB.replace("FILE", path.split("/")[-1]).replace("PATH", path).replace("HERE", str(HERE))
            return run(path.split("/")[-1][:-3], text, tasks)
        jobs = [(d, p, ["bmc", "prove", "cover"]) for d, p in good] + [(d, p, ["bmc"]) for d, p in broken]
        res = {p.split("/")[-1][:-3]: r for (d, p, _), r in zip(jobs, pool(one, jobs))}
        if "--json" in argv:
            print(json.dumps(res, ensure_ascii=False))
        bad = 0
        for (d, p, tasks), r in zip(jobs, res.values()):
            ok = all(r[t]["got"] == ("PASS" if p.startswith("rtl/") else "FAIL") for t in tasks)
            bad += not ok
            if not quiet or (not ok and "--json" not in argv):
                print(f"{'PASS' if ok else 'FAIL'}  {p:<34} " + "  ".join(f"{t}：{r[t]['got']}（{r[t]['secs']} s）" for t in tasks)
                      + (f"  第 {r['bmc']['step']} 步  {r['bmc']['line']}" if p.startswith("bugs/") else "") + "".join(r[t]["error"] for t in tasks))
        if "--brief" in argv and not bad:
            print(f"PASS  {'三种握手零件' if what == 'stream' else '仲裁器'}：对任意长的输入都证明了，写错的 {len(broken)} 份都找到了反例")
        return 1 if bad else 0
    if what == "tricks":
        res = tricks(only)
        if "--json" in argv:
            print(json.dumps(res, ensure_ascii=False))
        bad = 0
        for n, r in res.items():
            ok = all(r[k]["got"] == r[k]["want"] for k in ("before", "after"))
            bad += not ok
            if not quiet or (not ok and "--json" not in argv):
                print(f"{'PASS' if ok else 'FAIL'}  {n:<10} " + "  →  ".join(f"{r[k]['mode']} {r[k]['depth']} 步：{r[k]['got']}（第 {r[k]['step']} 步）{r[k]['error']}" for k in ("before", "after")))
        if "--brief" in argv and not bad:
            print(f"PASS  形式验证的 {len(res)} 种手法，加之前和加之后的结论都和书上写的一样")
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
