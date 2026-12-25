"""半路上估的 slack，和布完线以后真的，差多少？同一个 corner，按先后放在一张表里，几次运行可以并排。
只用标准库；时序由 OpenROAD 里的 OpenSTA 算。

    python3 tools/gds_estimate.py rv32 run [split10 …] [--hold] [--corner max_ss_100C_1v60]

流程每走几步就算一次时序，不过平时只看典型的 corner。这里把那几次检查换一个 corner 重做一遍，约束用那次运行自己记下的。
第一次算要半分钟左右，结果存在那次运行的目录里，再看就是读出来的。时钟树做好以前的检查不列：时钟还没有线可走，那时候的 slack 不作数。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gds import BUILD, GDS, native_env, need_final, step_dirs, step_id  # noqa: E402
from gds_report import num, table  # noqa: E402
from setup_gds import PDK_ROOT, VENV  # noqa: E402

# 检查之前做的是哪一步，决定这一行叫什么
WHEN = {"OpenROAD.CTS": "时钟树做好以后", "OpenROAD.ResizerTimingPostCTS": "修过 setup 和 hold 以后", "OpenROAD.GlobalRouting": "global routing 以后"}


def estimate(run: Path, k: int, done: list[Path], corner: str) -> dict:
    """第 k 步是一次半路上的时序检查：在 corner 里把它重做一遍。"""
    mid = done[k]
    out = run / f"estimate_{corner}" / mid.name.split("-")[0]
    st = out / "result" / "state_out.json"
    if not st.exists():
        sdc = mid / "resolved.sdc"
        if not sdc.exists():
            sys.exit(f"{mid.name} 里没有记下当时的约束")
        out.mkdir(parents=True, exist_ok=True)
        conf = json.loads((mid / "config.json").read_text())
        conf["DEFAULT_CORNER"] = corner
        conf["PNR_SDC_FILE"] = str(sdc)                    # 用当时的约束：设计目录里的 .sdc 后来可能改过
        (out / "config.json").write_text(json.dumps(conf))
        # 状态文件里记的是绝对路径；这次运行后来改过名字的话，换成现在的
        (out / "state_in.json").write_text(re.sub(re.escape(str(run.parent)) + r"/[^/]+/", lambda _: str(run) + "/", (done[k - 1] / "state_out.json").read_text()))
        r = subprocess.run([str(VENV / "bin/python"), "-B", "-m", "librelane.steps", "run", "--id", "OpenROAD.STAMidPNR", "--pdk-root", str(PDK_ROOT), "-c", str(out / "config.json"),
                            "-i", str(out / "state_in.json"), "-o", str(out / "result"), "--condensed", "--hide-progress-bar"], env=native_env(2), cwd=GDS, capture_output=True, text=True)
        if r.returncode or not st.exists():
            sys.exit("估算没有做成：\n" + (r.stdout + r.stderr)[-1500:])
    return json.loads(st.read_text())["metrics"]


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    corner = argv[argv.index("--corner") + 1] if "--corner" in argv else "max_ss_100C_1v60"
    kind = "hold" if "--hold" in argv else "setup"
    design, tags = argv[0], [t for t in argv[1:] if not t.startswith("--") and t != corner]
    key, last = f"timing__{kind}__ws__corner:{corner}", "真的线布完以后"
    cols: dict[str, dict[str, str]] = {}
    for tag in tags:
        need_final(design, tag)
        run = BUILD / design / tag
        done = [d for d in step_dirs(run) if (d / "state_out.json").exists()]
        name, col = "", {}
        for k, d in enumerate(done):
            name = WHEN.get(step_id(d), name)
            if step_id(d) == "OpenROAD.DetailedRouting":
                break
            if step_id(d) == "OpenROAD.STAMidPNR" and name:
                col[name] = num(estimate(run, k, done, corner).get(key), 3, True)
        col[last] = num(json.loads((run / "final" / "metrics.json").read_text()).get(key), 3, True)
        cols[tag] = col
    names = [n for n in [*WHEN.values(), last] if any(n in c for c in cols.values())]
    print(f"{design}，{corner}，{kind} slack，单位 ns")
    print(table(["做到哪里", *tags], [[n, *(cols[t].get(n, "—") for t in tags)] for n in names]))
    print("最后一行用真的线算，上面几行都是估的。")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
