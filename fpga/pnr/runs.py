"""同一个系统，换一处写法或者一个选项，各布局布线好几次，记下每次的最高频率。

    python3 runs.py list                       有哪些版本
    python3 runs.py run now shift -n 3         每个版本跑种子 1 – 3；跑过的不再跑
    python3 runs.py show now shift             一行一个版本：每颗种子的频率，中位数
    python3 runs.py path now 1                 某一次里最慢的那条路
    python3 runs.py report now                 第 1 颗种子的报告里，除了那条路以外的东西

结果存在 results/ 里，一起交进仓库：大的系统布一次要几分钟，没有必要每个人都重来一遍。
源代码、选项、工具的版本变了，存着的结果自动作废，重跑。
"""
import argparse
import hashlib
import json
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

import path as critical

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
B, R = HERE / "build", HERE / "results"
ECP5 = ["nextpnr-ecp5", "--25k", "--package", "CABGA381", "--speed", "6", "--lpf-allow-unconstrained"]
CLK = {"CLK_HZ": 25_804_800}                           # 串口的分频正好是 14，没有误差。和速度无关，但是每个版本要一样
BIG = {"synth": "synth_ecp5", "pnr": ECP5, "freq": 50, "set": CLK, "swap": {}, "cpu": ""}
ICE = ["nextpnr-ice40", "--hx8k", "--package", "ct256", "--pcf-allow-unconstrained"]
UART = {"top": "uart16550", "files": [f"soc/rtl/{f}.sv" for f in ("sfifo", "uart16_tx", "uart16_rx", "uart16550")], "synth": "synth_ice40", "pnr": ICE, "freq": 100, "set": {}}
FIR = {f: {"top": f, "files": ["fpga/fir/fir_pkg.sv", f"fpga/fir/{f}.sv"], "synth": "synth_ecp5", "pnr": ECP5, "freq": 200, "set": {}, "text": f"滤波器，{t}"}
       for f, t in (("fir_direct", "直接型"), ("fir_tree", "加法树"), ("fir_transposed", "转置型"))}
V = {
    # 整个系统（core_sys，64 KiB）
    "now":     {**BIG, "text": "现在的系统"},
    "shift":   {**BIG, "swap": {"fetch": "fpga/pnr/fetch__shift.sv"}, "text": "取指队列的第一版：出队要搬动"},
    "cmp":     {**BIG, "synth": "synth_lattice -family ecp5 -cmp2softlogic", "text": "比较器不用进位链，用查找表搭成树"},
    "nowide":  {**BIG, "synth": "synth_lattice -family ecp5 -nowidelut", "text": "不许用 PFUMX、L6MUX21 拼大函数"},
    "direct":  {**BIG, "set": {**CLK, "DC_WAYS": 1, "IC_WAYS": 1}, "text": "两级缓存改成直接映射"},
    "nodc":    {**BIG, "set": {**CLK, "DC_BYTES": 0}, "text": "不要数据缓存"},
    # 单独一个串口，iCE40 HX8K：布一次两三秒，适合做统计
    "uart":    {**UART, "text": "串口"},
    "div5":    {**UART, "set": {"DIV_RESET": 5}, "text": "串口，只把复位后的分频系数从 1 改成 5"},
    "dff":     {**UART, "synth": "synth_ice40 -dff", "text": "串口，综合时允许跨过触发器优化（-dff）"},
    "noabc":   {**UART, "synth": "synth_ice40 -noabc", "text": "串口，不用 ABC 揉查找表（-noabc）"},
    "goal12":  {**UART, "freq": 12, "text": "串口，目标只写 12 MHz"},
    "goal50":  {**UART, "freq": 50, "text": "串口，目标 50 MHz"},
    "goal200": {**UART, "freq": 200, "text": "串口，目标 200 MHz"},
    # fpga/fir 的三种滤波器，ECP5
    **FIR,
}


def sh(cmd: list[str], **kw) -> str:
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, **kw)
    if p.returncode:
        sys.exit(f"{cmd[0]} 失败：\n{p.stdout[-1500:]}")
    return p.stdout


def sources(v: dict) -> list[str]:
    if "files" in v:
        return [str(ROOT / f) for f in v["files"]]
    cmd = [sys.executable, "-B", str(ROOT / "soc/sim/build.py"), "--list"] + (["--cpu", v["cpu"]] if v["cpu"] else [])
    files = sh(cmd, cwd=ROOT / "soc").split() + [str(ROOT / f"fpga/board/rtl/{f}.sv") for f in ("por", "soc_fpga")]
    return [str(ROOT / v["swap"][Path(f).stem]) if Path(f).stem in v["swap"] else f for f in files]


def key(name: str) -> str:
    """代码（去掉注释和空白）、选项、工具版本的指纹"""
    v, h = V[name], hashlib.sha256()
    for f in sources(v):
        text = re.sub(r"//[^\n]*", "", Path(f).read_text(encoding="utf-8"))
        h.update(re.sub(r"\s+", " ", text).encode())
    h.update(repr((v["synth"], v["pnr"], v["freq"], sorted(v["set"].items()))).encode())
    h.update((sh(["yosys", "-V"]).split("(")[0] + sh([v["pnr"][0], "-V"]).split("(Version")[-1]).encode())
    return h.hexdigest()[:16]


def fingerprint(net: Path) -> str:
    """网表的指纹：有哪些单元，参数是什么，怎样相连。名字和源文件的行号不算。两个版本指纹相同，就是同一个电路"""
    top = max(json.loads(net.read_text(encoding="utf-8"))["modules"].values(), key=lambda m: len(m["cells"]))
    body = sorted(json.dumps([c["type"], c["parameters"], c["connections"]], sort_keys=True) for c in top["cells"].values())
    return hashlib.sha256("\n".join(body).encode()).hexdigest()[:16]


def stored(name: str, k: str) -> dict:
    f = R / f"{name}.json"
    d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    return d if d.get("key") == k else {"key": k, "runs": {}}


def run(names: list[str], seeds: int) -> None:
    B.mkdir(exist_ok=True), R.mkdir(exist_ok=True)
    for name in names:
        v, k = V[name], key(name)
        top = v.get("top", "soc_fpga")
        d = stored(name, k)
        todo = [s for s in range(1, seeds + 1) if str(s) not in d["runs"]]
        if not todo:
            continue
        net = B / f"{name}_{k}.json"
        if not net.exists():
            par = " ".join(f"-set {a} {b}" for a, b in v["set"].items())
            sh(["yosys", "-q", "-p", f"read_verilog -sv {' '.join(sources(v))}; " + (f"chparam {par} {top}; " if par else "") + f"{v['synth']} -top {top} -json {net}"])
        for s in todo:
            t, rep = time.time(), B / f"{name}_{s}.report"
            sh([*v["pnr"], "--json", str(net), "--freq", str(v["freq"]), "--seed", str(s), "--timing-allow-fail", "--report", str(rep), "--write", str(B / f"{name}_{s}.placed"), "--log", str(B / f"{name}_{s}.log"), "--quiet"])
            c = critical.load(str(rep))
            d["used"], d["net"] = c["used"], d.get("net") or fingerprint(net)
            if s == 1:
                d["log"] = digest(B / f"{name}_{s}.log")
            d["runs"][str(s)] = {"fmax": round(c["fmax"], 2), "secs": round(time.time() - t, 1), "steps": [{k2: (round(x[k2], 3) if isinstance(x[k2], float) else x[k2]) for k2 in ("kind", "ns", "net", "loc", "from")} for x in c["steps"]] if s <= 3 else []}
            (R / f"{name}.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
            print(f"{name:8s} 种子 {s}  {c['fmax']:6.2f} MHz  {time.time() - t:.0f} s", flush=True)


def digest(log: Path) -> dict:
    """日志里值得留下的几样：布局每一轮的线长，布局后和布线后的估计，余量的分布"""
    t = log.read_text(encoding="utf-8")
    hist = re.findall(r"^Info: \[ *(-?\d+), *(-?\d+)\) \|(\**)", t, re.M)
    n = len(hist) // 2
    star = [int(x) for x in re.findall(r"\* represents (\d+) endpoint", t)] or [1]
    return {"heap": [[int(x) for x in m] for m in re.findall(r"type ALL: wirelen solved = (\d+), spread = (\d+), legal = (\d+)", t)],
            "refine": [int(x) for x in re.findall(r"timing cost = \d+, wirelen = (\d+)", t)],
            "guess": float(re.findall(r"Max frequency for clock[^:]*: ([\d.]+) MHz", t)[0]), "star": star[-1],
            "slack": [[int(a), int(b), len(s)] for a, b, s in hist[n:]]}


def data(name: str) -> dict:
    """存着的结果。源代码后来改过也照样给，但是要说一声：这些数是旧版本的"""
    f = R / f"{name}.json"
    d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"runs": {}}
    if not d["runs"]:
        sys.exit(f"还没有 {name} 的结果，先运行 python3 runs.py run {name}")
    if d["key"] != key(name):
        print(f"注意：{name} 的结果是源代码改动之前量的。重新量：python3 runs.py run {name}", file=sys.stderr if "json" in sys.argv else sys.stdout)
    return d


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["list", "run", "show", "path", "report", "json", "stale"])
    ap.add_argument("names", nargs="*")
    ap.add_argument("-n", type=int, default=0, help="跑几颗种子")
    a = ap.parse_args()
    if a.what == "list":
        for n, v in V.items():
            print(f"{n:8s} {v['text']}")
    elif a.what == "stale":
        print(" ".join(n for n in a.names if (R / f"{n}.json").exists() and json.loads((R / f"{n}.json").read_text(encoding="utf-8"))["key"] != key(n)) or "全部是最新的")
    elif a.what == "run":
        run(a.names, a.n or 3)
    elif a.what == "report":
        d = data(a.names[0])
        g, r = d["log"], d["runs"]["1"]
        print("用了：" + "  ".join(f"{k} {v}" for k, v in sorted(d["used"].items(), key=lambda kv: -kv[1]) if v > 1))
        print(f"布局：{len(g['heap'])} 轮，线长 {g['heap'][0][2]} → {g['heap'][-1][2]}；再用退火修 {len(g['refine'])} 次，→ {g['refine'][-1]}")
        print(f"最高频率：布局之后估计 {g['guess']:.1f} MHz，布线之后 {r['fmax']:.1f} MHz")
        print(f"每个终点还剩多少余量（ns），一个 * 是 {g['star']} 个终点：")
        for lo, hi, n in g["slack"]:
            print(f"  {lo / 1000:6.2f} – {hi / 1000:6.2f}  {'*' * n}")
    elif a.what == "path":
        d, seed = data(a.names[0]), a.names[1]
        steps = d["runs"][seed]["steps"]
        t = 0.0
        for r in critical.summary({"steps": steps}):
            t += r["ns"]
            print(f"{r['ns']:6.2f}  {t:6.2f} ns  其中连线 {r['wire']:5.2f}  {r['net']}")
        wire = sum(s["ns"] for s in steps if s["kind"] == "routing")
        print(f"最高频率 {d['runs'][seed]['fmax']:.1f} MHz；这条路 {t:.2f} ns = 逻辑 {t - wire:.2f} + 连线 {wire:.2f}")
    else:
        out = {}
        for n in a.names:
            if a.n:
                run([n], a.n)
            d = data(n)
            f = [r["fmax"] for _, r in sorted(d["runs"].items(), key=lambda kv: int(kv[0]))][:a.n or None]
            out[n] = {"text": V[n]["text"], "fmax": f, "used": d["used"], "net": d.get("net", ""), "runs": d["runs"]}
        if a.what == "json":
            print(json.dumps(out, ensure_ascii=False))
            return 0
        for n, d in out.items():
            f = d["fmax"]
            print(f"{d['text']}\n  {len(f)} 颗种子：" + " ".join(f"{x:.1f}" for x in f[:16]) + f"\n  最小 {min(f):.1f}  中位 {statistics.median(f):.1f}  最大 {max(f):.1f} MHz；查找表 {d['used'].get('TRELLIS_COMB') or d['used'].get('ICESTORM_LC', 0)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
