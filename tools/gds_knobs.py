"""四个小实验：一次只拧一个旋钮，看版图怎样变。用 designs/mul（8×8 乘法器），每个取值都从头跑一遍流程。只用标准库。

    python3 tools/gds_knobs.py util        利用率：单元占摆放区域的几成
    python3 tools/gds_knobs.py aspect      高宽比：芯片是方的还是长条的
    python3 tools/gds_knobs.py period      时钟周期
    python3 tools/gds_knobs.py layer       信号线最高能用到第几层金属
    后面加 --show：只列已经做过的结果，不再跑；--jobs 4：占用几个核

跑过的取值不会重跑；想重来，删掉 asic/gds/build/mul/ 里对应的目录。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import ROOT  # noqa: E402
from gds import BUILD, errors, step_dirs, step_id  # noqa: E402
from gds_report import find, num, say, summary, table  # noqa: E402

KNOBS = {   # 名字: (流程的变量, 各个取值；第一个是 config.yaml 里写的，用平常那次运行的结果)
    "util": ("FP_CORE_UTIL", ("50", "30", "70", "90")),
    "aspect": ("FP_ASPECT_RATIO", ("1", "2", "5")),
    "period": ("CLOCK_PERIOD", ("10", "16", "8", "6", "4")),
    "layer": ("RT_MAX_LAYER", ("met5", "met4", "met3", "met2")),
}


def tag(knob: str, v: str) -> str:
    return "run" if v == KNOBS[knob][1][0] else f"{knob}_{v.replace('.', 'p')}"


def ended(run: Path) -> bool:
    """跑到头了：要么做完，要么流程自己报错退出。中途被打断的不算，下次重来。"""
    log = run.parent / (run.name + ".log")
    return (run / "final" / "metrics.json").exists() or (run.exists() and log.exists() and "LibreLane will now quit" in log.read_text(encoding="utf-8", errors="replace"))


def verdict(run: Path) -> str:
    """做完了没有；没有做完，停在哪一步、为什么。"""
    if (run / "final" / "metrics.json").exists():
        m = json.loads((run / "final" / "metrics.json").read_text())
        n = [f"{name} 不过" for name, k in (("setup", "timing__setup__ws"), ("hold", "timing__hold__ws")) if float(m.get(k) or 0) < 0]
        n += [f"{name} {int(float(m[k]))} 处" for name, k in (("DRC", "magic__drc_error__count"), ("LVS", "design__lvs_error__count"), ("天线", "antenna__violating__nets")) if float(m.get(k) or 0)]
        return "全过" if not n else "★ " + "、".join(n)
    ds = step_dirs(run)
    if not ds:
        return "没有跑"
    log = run.parent / (run.name + ".log")
    why = [re.sub(r"\[[\d:]+\]\s*", "", x) for x in errors(log.read_text(encoding="utf-8"))] if log.exists() else []
    code = next((m[0] for x in why for m in [re.search(r"\[?\b[A-Z]{3}-\d{4}\b.*", x)] if m), why[0] if why else "")
    crash = re.search(r"Signal (\d+) received", log.read_text(encoding="utf-8")) if log.exists() else None
    if crash:
        code = f"工具自己崩溃了（Signal {crash[1]}）"
    return f"停在 {step_id(ds[-1])}" + (f"：{code.strip()[:70]}" if code else "")


def routing(run: Path) -> tuple[str, str]:
    """detailed routing 第一遍走完有多少处冲突；又拆了几遍才清零。"""
    d = find(run, "OpenROAD.DetailedRouting")
    f = d / "state_out.json" if d else None
    if not f or not f.exists():
        return "—", "—"
    m = json.loads(f.read_text())["metrics"]
    its = [m[k] for k in sorted((k for k in m if re.fullmatch(r"route__drc_errors__iter:\d+", k)), key=lambda k: int(k.split(":")[1]))]
    done = next((i for i, v in enumerate(its) if v == 0), None)
    return num(its[0], 0), "没有清零" if done is None else str(done)


def show(knob: str) -> None:
    var, values = KNOBS[knob]
    rows, stuck = [], []
    for v in sorted(values, key=lambda x: (len(x), x) if knob == "layer" else float(x), reverse=knob in ("period", "layer")):
        run = BUILD / "mul" / tag(knob, v)
        if not ended(run):
            continue
        s = summary(run) if (run / "final" / "metrics.json").exists() else None
        vio, again = routing(run)
        name = v + "%" if knob == "util" else v
        res = verdict(run)
        if not s:
            stuck.append(f"{name}：{res}")
            res = "★ 没有做完"
        fl = (lambda k, d=0, sign=False: num(s[k], d, sign) if s else "—")
        die = f"{s['die'][0]:.0f} × {s['die'][1]:.0f}" if s else "—"
        full = f"{float(s['util']) * 100:.0f}%" if s else "—"
        wire = num(float(s["wire"]) / 1000, 2) if s else "—"
        typ = next((p for c, p in s["power"].items() if c.startswith("nom_tt")), None) if s else None
        rows.append({
            "util": [name, die, full, fl("cells"), wire, vio, again, fl("setup_ws", 2, True), res],
            "aspect": [name, die, full, fl("cells"), wire, vio, again, fl("setup_ws", 2, True), res],
            "period": [name, f"{1000 / float(v):.0f}" if knob == "period" else "", fl("cells"), fl("cell_area"), fl("rep_buf"), wire, fl("setup_ws", 2, True), f"{typ[3] * 1e3:.2f}" if typ else "—", res],
            "layer": [name, wire, fl("vias"), vio, again, fl("setup_ws", 2, True), res],
        }[knob])
    if not rows:
        print(f"还没有做过的结果：先运行 make knobs K={knob}")
        return
    head = {
        "util": ["设定", "芯片 µm", "利用率", "单元", "线长 mm", "冲突", "返工", "setup", "结果"],
        "aspect": ["高 / 宽", "芯片 µm", "利用率", "单元", "线长 mm", "冲突", "返工", "setup", "结果"],
        "period": ["周期 ns", "MHz", "单元", "面积 µm²", "加的缓冲器", "线长 mm", "setup", "功耗 mW", "结果"],
        "layer": ["最高层", "线长 mm", "通孔", "冲突", "返工", "setup", "结果"],
    }[knob]
    print(table(head, rows))
    say("setup 是九个 corner 里最差的 slack，单位 ns。" + ("加的缓冲器是流程为扇出、边沿、setup、hold 加的；功耗是典型 corner 的。" if knob == "period"
        else "冲突：detailed routing 走完第一遍时有几处；返工：又拆了几遍才清零。"))
    for x in stuck:
        say(x)


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in KNOBS:
        print(__doc__)
        return 0 if not argv or argv[0] in ("-h", "--help") else 2
    knob = argv[0]
    jobs = argv[argv.index("--jobs") + 1] if "--jobs" in argv else "4"
    if "--show" not in argv:
        var, values = KNOBS[knob]
        for v in values:
            t = tag(knob, v)
            if ended(BUILD / "mul" / t):
                continue
            print(f"── {var} = {v}（{t}）", flush=True)
            subprocess.run([sys.executable, "-B", str(ROOT / "tools" / "gds.py"), "run", "mul", "--tag", t, "--jobs", jobs, *([] if t == "run" else ["-c", f"{var}={v}"])])
    show(knob)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
