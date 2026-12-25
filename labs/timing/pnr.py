"""把设计放进 iCE40 HX8K，问 nextpnr 能跑多快，并把最慢的那条路拆成四份：t_cq、逻辑、连线、t_su。

    python3 pnr.py mulreg.sv --top mulreg                  布一次，打印四份各多少
    python3 pnr.py mulreg.sv --top mulreg --seeds 10       换十颗种子各布一次，每颗一行，最后给最小、中位、最大
    python3 pnr.py mulreg.sv --top mulreg --freq 100       目标 100 MHz，打印工具自己的结论和余量的分布
    python3 pnr.py mulcut.sv --top mulcut -P "-set S 3"    改参数

种子决定布局时从哪里开始摆。电路完全一样，结果也会差几个百分点，所以比较两个设计要多布几次。
"""
import argparse
import re
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BUILD = Path("build/pnr")
KINDS = ("clk-to-q", "logic", "routing", "setup")            # 报告里每一行开头的四种名字


def sh(cmd: list[str], what: str) -> None:
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        sys.exit(f"{what}失败：\n{p.stdout[-3000:]}")


def synth(files: list[str], top: str, params: str = "") -> Path:
    """综合一次，得到 nextpnr 要的网表。"""
    BUILD.mkdir(parents=True, exist_ok=True)
    out = BUILD / (re.sub(r"\W+", "_", f"{Path(files[-1]).stem} {top} {params}").strip("_") + ".json")
    chp = f"chparam {params} {top}; " if params else ""
    sh(["yosys", "-q", "-p", f"read_verilog -sv {' '.join(files)}; {chp}synth_ice40 -top {top} -json {out}"], "综合")
    return out


def place(net: Path, seed: int = 1, freq: str = "") -> str:
    """布局布线一次，返回 nextpnr 的日志。"""
    log = net.with_suffix(f".s{seed}.log")
    sh(["nextpnr-ice40", "--hx8k", "--package", "ct256", "--json", str(net), "--pcf-allow-unconstrained", "--seed", str(seed), "--quiet",
        "--log", str(log)] + (["--freq", freq, "--timing-allow-fail"] if freq else []), "布局布线")
    return log.read_text(encoding="utf-8", errors="replace")


def parse(log: str) -> dict:
    """从日志里取出逻辑单元数、最高频率，把最慢的那条路按种类加起来。"""
    r = {"lc": int(re.search(r"ICESTORM_LC:\s+(\d+)/", log).group(1)),
         "ff": sum(int(x) for x in re.findall(r"(\d+) LCs used as (?:LUT4 and )?DFF", log)),
         "fmax": float(re.findall(r"Max frequency for clock[^:]*: ([\d.]+) MHz", log)[-1])}
    path = re.search(r"Critical path report for clock .*?\n(.*?)Info: [\d.]+ ns logic", log, re.S).group(1)
    steps = re.findall(r"^Info:\s+(clk-to-q|logic|routing|setup)\s+[\d.]+\s+([\d.]+)\s+(?:Source|Net)\s", path, re.M)
    r.update({kind: 0.0 for kind in KINDS})
    r["total"] = 0.0
    for kind, total in steps:                                # 用累加到这里的时间相减，四舍五入的误差才不会越积越多
        r[kind] += float(total) - r["total"]
        r["total"] = float(total)
    r["levels"] = sum(kind == "logic" for kind, _ in steps)
    return r


def run(files: list[str], top: str, params: str = "", seeds: int = 5) -> list[dict]:
    net = synth(files, top, params)
    with ThreadPoolExecutor(4) as pool:
        return list(pool.map(lambda s: parse(place(net, s)), range(1, seeds + 1)))


def median(rs: list[dict]) -> dict:
    """最高频率排在正中间的那一次（种子数取单数，中位数就是真实的一次布线）。"""
    return sorted(rs, key=lambda r: r["fmax"])[len(rs) // 2]


def line(r: dict) -> str:
    return f"{r['fmax']:6.2f} MHz  最慢的路 {r['total']:5.2f} ns = t_cq {r['clk-to-q']:.2f} + 逻辑 {r['logic']:.2f} + 连线 {r['routing']:.2f} + t_su {r['setup']:.2f}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--top", required=True)
    ap.add_argument("-P", default="", metavar='"-set W 32"')
    ap.add_argument("--seeds", type=int, default=1)
    ap.add_argument("--freq", default="", metavar="MHz")
    ap.add_argument("--least", type=float, default=0, metavar="MHz", help="检查练习用：中位数低于它就算不通过")
    a = ap.parse_args()
    if a.freq:
        log = place(synth(a.files, a.top, a.P), 1, a.freq)
        print(re.findall(r"^(?:Info|Warning): Max frequency.*$", log, re.M)[-1])        # 达不到目标时，这一行的开头是 Warning
        print(re.findall(r"^Info: Slack histogram:\n(?:Info: .*\n)+", log, re.M)[-1].rstrip())
        return 0
    rs = run(a.files, a.top, a.P, a.seeds)
    print(f"{rs[0]['lc']} 个逻辑单元，其中 {rs[0]['ff']} 个用到了触发器")
    for i, r in enumerate(rs):
        print((f"  种子 {i + 1:2d}  " if a.seeds > 1 else "  ") + line(r))
    if a.seeds > 1:
        f = [r["fmax"] for r in rs]
        print(f"最小 {min(f):.2f}  中位 {statistics.median(f):.2f}  最大 {max(f):.2f} MHz，最大比最小高 {(max(f) / min(f) - 1) * 100:.1f}%")
        if a.least:
            ok = statistics.median(f) >= a.least
            print(f"{'PASS' if ok else 'FAIL'}  {a.top}：最高频率的中位数 {statistics.median(f):.2f} MHz，要求不低于 {a.least:g} MHz")
            return 0 if ok else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
