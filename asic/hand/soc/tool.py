"""工具这一边：标准流程（LibreLane）在许多种设置下，把同一颗处理器做成什么样。只用标准库。

    python3 tool.py list                    有哪些设置，各改了什么
    python3 tool.py try NAME …              跑到 global routing 为止（先看估计值，几分钟一个）；结果记进 results.json
    python3 tool.py full NAME …             接着跑到头：真的布线，九个 corner，DRC、LVS
    python3 tool.py table [正则]            把量过的排成一张表

所有设置都从 core/config.yaml 出发，SETS 里只写和它不同的几项。运行放在 build/tool/<名字>/。
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import gds  # noqa: E402
import gds_estimate  # noqa: E402
import gds_report  # noqa: E402

gds.BUILD = HERE / "build"                                     # 不碰 asic/gds 那一章自己的结果
OUT = HERE / "results.json"
LAST = "OpenROAD.STAMidPNR-3"                                  # “试一试”停在这里：线还没有真的布，用估的
SLOW, FAST, TYP = "max_ss_100C_1v60", "min_ff_n40C_1v95", "nom_tt_025C_1v80"
ICG = ["SYNTH_CLOCKGATE_MIN_WIDTH=4", "SYNTH_CLOCKGATE_POSEDGE_ICG=sky130_fd_sc_hd__dlclkp_1/GATE/CLK/GCLK"]

SETS: dict[str, list[str]] = {"base": []}
for _s in ("AREA 0", "AREA 1", "AREA 2", "AREA 3", "AREA 4", "DELAY 0", "DELAY 1", "DELAY 2", "DELAY 3", "DELAY 4"):
    _n = _s.replace(" ", "").lower().replace("area", "a").replace("delay", "d")
    SETS[f"syn_{_n}"] = [f"SYNTH_STRATEGY={_s}"]
    SETS[f"icg_{_n}"] = [f"SYNTH_STRATEGY={_s}", *ICG]


def extra_sets() -> None:
    """sets.json 里另外加的设置：{"名字": ["变量=值", …]}，或者 {"名字": {"from": "另一个名字", "set": [...]}}"""
    f = HERE / "sets.json"
    if f.exists():
        for k, v in json.loads(f.read_text(encoding="utf-8")).items():
            SETS[k] = v if isinstance(v, list) else [*SETS[v["from"]], *v["set"]]


extra_sets()


def merged(name: str) -> list[str]:
    """同一个变量写了两次，后面的算数。"""
    out: dict[str, str] = {}
    for x in SETS[name]:
        k, _, v = x.partition("=")
        out[k] = v
    return [f"{k}={v}" for k, v in out.items() if k != "cfg"]


def cfg_of(name: str) -> str:
    """cfg=real.yaml：不从 config.yaml 出发，换一份。"""
    return next((x[4:] for x in reversed(SETS[name]) if x.startswith("cfg=")), "")


_lock = threading.Lock()


def save(name: str, row: dict) -> None:
    with _lock:
        db = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
        db.setdefault(name, {}).update(row)
        OUT.write_text(json.dumps(db, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def go(name: str, to: str, start: str = "", jobs: int = 2) -> int:
    """真正跑流程的是另一个进程：两个一起跑时，各自的输出进各自的文件。"""
    (HERE / "build").mkdir(exist_ok=True)
    order = json.dumps({"tag": name, "cfg": cfg_of(name), "from": start, "to": to, "config": merged(name), "skip": [], "extra": [], "runtime": "native", "jobs": jobs})
    with open(HERE / "build" / f"core_{name}.txt", "a", encoding="utf-8") as f:
        return subprocess.run([sys.executable, "-B", __file__, "_run", order], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT).returncode


def synth(name: str) -> int:
    """只综合。"""
    return go(name, "Yosys.Synthesis")


def metrics(d: Path) -> dict:
    return json.loads((d / "state_out.json").read_text(encoding="utf-8"))["metrics"]


def try_one(name: str, jobs: int = 2, to: str = LAST) -> dict:
    (HERE / "build").mkdir(exist_ok=True)
    rc = go(name, to, jobs=jobs)
    run = gds.BUILD / "core" / name
    row: dict = {"set": merged(name), "rc": rc}
    syn = gds_report.find(run, "Yosys.Synthesis", 0)
    if syn and (syn / "state_out.json").exists():
        m = metrics(syn)
        row |= {"syn_cells": m.get("design__instance__count"), "syn_area": round(float(m.get("design__instance__area", 0)))}
    pre = gds_report.find(run, "OpenROAD.STAPrePNR", 0)
    if pre and (pre / "state_out.json").exists():
        m = metrics(pre)
        row |= {"pre_setup": m.get(f"timing__setup__ws__corner:{SLOW}") or m.get("timing__setup__ws")}
    done = [d for d in gds.step_dirs(run) if (d / "state_out.json").exists()]
    if rc == 0 and done and gds.step_id(done[-1]) == "OpenROAD.STAMidPNR" and to == LAST:
        m = metrics(done[-1])
        row |= {"cells": m["design__instance__count__stdcell"], "area": round(float(m["design__instance__area__stdcell"])), "core": round(float(m["design__core__area"])), "util": round(float(m["design__instance__utilization"]), 4),
                "wire": round(float(m.get("global_route__wirelength") or 0)), "clkbuf": m.get("design__instance__count__class:clock_buffer"), "rep_buf": m.get("design__instance__count__class:timing_repair_buffer"),
                "power_est": m.get("power__total"), "setup_tt": m.get(f"timing__setup__ws__corner:{TYP}"), "period": json.loads((run / "resolved.json").read_text())["CLOCK_PERIOD"]}
        k = len(done) - 1
        slow, fast = gds_estimate.estimate(run, k, done, SLOW), gds_estimate.estimate(run, k, done, FAST)
        row |= {"est_setup": slow.get(f"timing__setup__ws__corner:{SLOW}"), "est_tns": slow.get(f"timing__setup__tns__corner:{SLOW}"), "est_hold": fast.get(f"timing__hold__ws__corner:{FAST}"),
                "est_slew": slow.get(f"design__max_slew_violation__count__corner:{SLOW}")}
    save(name, row)
    return row


def full_one(name: str, jobs: int = 2) -> dict:
    run = gds.BUILD / "core" / name
    done = [d for d in gds.step_dirs(run) if (d / "state_out.json").exists()] if run.exists() else []
    rc = go(name, "", "next" if done else "", jobs)
    row: dict = {"set": merged(name), "full_rc": rc}
    if (run / "final" / "metrics.json").exists():
        s = gds_report.summary(run)
        c = gds_report.corner_rows(gds_report.load(run))
        row["final"] = {k: s[k] for k in ("period", "die", "die_area", "core_area", "cells", "cell_area", "util", "flops", "clkbuf", "hold_buf", "rep_buf", "diodes", "wire", "vias", "setup_ws", "setup_vio", "hold_ws", "hold_vio", "slew",
                                          "drc_route", "drc_magic", "lvs", "antenna", "xor", "disconnected", "pg", "seconds")}
        row["final"]["power"] = {k: v[3] for k, v in s["power"].items()}
        row["final"]["corners"] = {r["corner"]: [r["setup_ws"], r["hold_ws"], r["slew"]] for r in c}
    save(name, row)
    return row


def num(v, f: str = ",.0f") -> str:
    return "—" if v is None else format(float(v), f)


def line(name: str, r: dict) -> str:
    a = f"{name:<18}{num(r.get('syn_area')):>8}{num(r.get('area')):>9}{num(r.get('core')):>9}{num(100 * r['util'], '.0f') + '%' if 'util' in r else '—':>5}{num(r.get('wire')):>9}{num(r.get('est_setup'), '+.2f'):>8}{num(r.get('est_hold'), '+.2f'):>7}"
    a += f"{num(1000 * r['power_est'], '.2f') if r.get('power_est') else '—':>7}"
    if "final" in r:
        f = r["final"]
        bad = [k for k in ("drc_route", "drc_magic", "lvs", "antenna", "xor", "disconnected", "pg", "setup_vio", "hold_vio") if float(f.get(k) or 0)]
        a += f"  | {num(f['cell_area']):>8}{num(f['core_area']):>9}{100 * float(f['util']):>4.0f}%{float(f['setup_ws']):>+7.2f}{float(f['hold_ws']):>+7.3f}{1000 * f['power'].get(TYP, 0):>7.2f}  {'全过' if not bad else '★ ' + ' '.join(bad)}"
    return a


HEAD = f"{'':<18}{'综合':>6}{'单元':>7}{'核心':>7}{'占':>4}{'线长':>7}{'setup':>8}{'hold':>7}{'mW':>7}  | 布完线以后：单元、核心、占、setup、hold、mW"


def main(a: list[str]) -> int:
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if a[0] == "_run":
        o = json.loads(a[1])
        return gds.cmd_run(gds.pick_runtime("native", o["jobs"]), str(HERE / "core"), o)
    if a[0] == "list":
        for k in SETS:
            print(f"{k:<18}{'  '.join(merged(k)) or '（core/config.yaml 原样）'}")
        return 0
    if a[0] == "table":
        db = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
        print(HEAD)
        for k, r in db.items():
            if len(a) < 2 or re.search(a[1], k):
                print(line(k, r))
        return 0
    if a[0] in ("try", "full", "synth"):
        os.nice(10)
        names = [n for n in a[1:] if not n.startswith("-")]
        jobs, par = 2, 2
        for x in a[1:]:
            if x.startswith("-j"):
                jobs = int(x[2:])
            if x.startswith("-p"):
                par = int(x[2:])
        miss = [n for n in names if n not in SETS]
        if miss:
            sys.exit("没有这样的设置：" + " ".join(miss))
        print(HEAD, flush=True)
        with cf.ThreadPoolExecutor(par) as ex:
            f = {ex.submit(full_one, n, jobs) if a[0] == "full" else ex.submit(try_one, n, jobs, LAST if a[0] == "try" else "OpenROAD.STAPrePNR"): n for n in names}
            for x in cf.as_completed(f):
                try:
                    r = x.result()
                    db = json.loads(OUT.read_text(encoding="utf-8"))
                    print(line(f[x], db[f[x]]) + ("" if not (r.get("rc") or r.get("full_rc")) else f"   退出码 {r.get('rc') or r.get('full_rc')}"), flush=True)
                except (Exception, SystemExit) as e:                       # 一个做不成，别的接着做
                    print(f"{f[x]:<18} 没有做成：{e!r}"[:400], flush=True)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
