#!/usr/bin/env python3
"""抓虫大赛的裁判：拿你的测试台去测 ptimer 的 14 个版本（2 份正确的，12 份有错的），打印计分板。

    python3 -B judge.py ex/bughunt                       评整个文件夹：每份测试台各评一次，抓到的合起来算
    python3 -B judge.py ex/bughunt/tb_hunt.sv            只评一份
    python3 -B judge.py --try 07 ex/bughunt/tb_hunt.sv   只在 07 号上跑，原样打印测试台说的话，并留下波形
                                                         00 是正确的设计（甲），00b 是正确的设计（乙）

文件名决定它是哪一种测试台：
    tb_名字.sv      SystemVerilog。顶层模块和文件同名。默认用 Icarus；文件里写一行“// 仿真器：verilator”就改用 Verilator
    test_名字.py    cocotb
    名字.sby        SymbiYosys。[files] 里的 ptimer.sv 就是被测的设计
被测的设计永远叫 ptimer.sv，裁判把它和测试台放进 build/judge/ 下各自的目录里运行。别的文件用 `include（.sv）、import（.py）或 [files]（.sby）带进来。

判法：
    测试台打印 PASS 并正常结束，算“放行”；打印 FAIL、断言报错、异常退出、没打印 PASS 就结束、超时没有跑完，算“报错”。
    正确的设计被报错，叫误报，总分就是 0。.sby 只有求解器真的给出反例才算报错，没有结论不算。
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
GOOD = [("00", HERE / "golden" / "ptimer.sv"), ("00b", HERE / "golden" / "ptimer_b.sv")]
BAD = [(p.stem, p) for p in sorted((HERE / "bugs").glob("[0-9][0-9].sv"))]
WORK = HERE / "build" / "judge"
SORRY = "sorry: constant selects in always_"          # Icarus 的一句无害的提示，见附录“工具命令”
PLUS: list[str] = []                                   # --plus 给测试台的运行参数
LIMIT = 300 if os.environ.get("COURSE_BOOK") else 60    # 每个版本最多跑多少秒。构建网页时机器可能很忙，放宽一些


def tool_env() -> dict[str, str]:
    sys.path.insert(0, str(HERE.parents[1] / "tools"))
    import env
    return env.tool_env()


@dataclass
class Bench:
    kind: str                                          # icarus | verilator | cocotb | sby
    path: Path

    @property
    def tag(self) -> str:
        return {"icarus": "Icarus Verilog", "verilator": "Verilator", "cocotb": "cocotb", "sby": "SymbiYosys"}[self.kind]


@dataclass
class Verdict:
    state: str                                         # pass 放行 | fail 报错 | hang 超时 | mute 没打印 PASS | none 没有结论 | broken 测试台自己有问题
    text: str                                          # 测试台说的话

    @property
    def why(self) -> str:
        """第一句有用的话。"""
        for rx in (r"^\s*FAIL.*", r".*\b(?:AssertionError|failed assertion)\b.*", r".*(?:error|Error|ERROR|FATAL).*"):
            m = re.search(rx, self.text, re.M)
            if m:
                return m.group(0).strip()[:200]
        lines = [t for t in self.text.split("\n") if t.strip()]
        return lines[-1].strip()[:200] if lines else "什么也没有打印"


def sh(cmd: list[str], cwd: Path, limit: float, env: dict[str, str]) -> tuple[int | None, str]:
    """运行一条命令；超时返回 None，并把它带起来的进程一起停掉。"""
    p = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        out, _ = p.communicate(timeout=limit)
        rc: int | None = p.returncode
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, _ = p.communicate()
        rc = None
    text = out.decode("utf-8", "replace")
    return rc, "\n".join(t for t in text.split("\n") if SORRY not in t)


def says_pass(rc: int | None, text: str) -> Verdict:
    if rc is None:
        return Verdict("hang", text)
    if re.search(r"^\s*FAIL|^ERROR: ", text, re.M):    # ERROR：Icarus 的断言不成立时只打印这一行，退出码还是 0，测试台也会照样打印 PASS
        return Verdict("fail", text)
    if rc:
        return Verdict("fail", text)
    if re.search(r"^\s*PASS", text, re.M):
        return Verdict("pass", text)
    return Verdict("mute", text + "\n（结束了，却没有打印 PASS）")


# ───────────────────────────── 四种测试台各怎么运行 ─────────────────────────────
def run_sv(b: Bench, d: Path, limit: float, env: dict, wave: bool) -> Verdict:
    top, inc = b.path.stem, f"-I{b.path.parent}"
    if b.kind == "icarus":
        rc, out = sh(["iverilog", "-g2012", "-Wall", "-Wno-timescale", inc, "-s", top, "-o", "sim.vvp", "ptimer.sv", str(b.path)], d, limit, env)
        run = ["vvp", "-n", "-i", "sim.vvp"]       # -i：打印的东西马上送出来，超时被停掉时才不会一起丢掉
    else:                                              # -O0：省下的编译时间远多于多花的仿真时间
        rc, out = sh(["verilator", "--binary", "--timing", "--assert", *(["--trace-vcd"] if wave else []), "-CFLAGS", "-O0", "-Wno-fatal", "-Wno-lint", "-Wno-style",
                      "-Wno-TIMESCALEMOD", "--quiet", inc, "--top-module", top, "-Mdir", "v", "-o", "sim", "ptimer.sv", str(b.path)], d, max(limit, 300), env)
        run = ["v/sim", "+verilator+quiet"]
    if rc != 0:
        return Verdict("broken", out + "\n（测试台没有通过编译）")
    return says_pass(*sh(run + PLUS + (["+wave"] if wave else []), d, limit, env))


def run_cocotb(b: Bench, d: Path, limit: float, env: dict, wave: bool) -> Verdict:
    """cocotb 住在 OSS CAD Suite 自带的 Python 里，所以换成那个 Python 再运行一次本文件。"""
    cmd = ["tabbypy3", "-B", str(Path(__file__).resolve()), "--cocotb-child", str(b.path)] + (["--wave"] if wave else [])
    rc, out = sh(cmd, d, limit, env)
    return says_pass(rc, out) if rc != 3 else Verdict("broken", out)


def cocotb_child(test: Path, wave: bool) -> int:
    from cocotb_tools.check_results import get_results
    from cocotb_tools.runner import get_runner
    d = Path.cwd()
    sys.path.insert(0, str(test.parent))               # runner 把 sys.path 原样交给仿真器里的 Python，测试台才找得到
    r = get_runner("icarus")
    r.build(sources=[d / "ptimer.sv"], hdl_toplevel="ptimer", build_dir=d / "c", always=True, timescale=("1ns", "1ps"), waves=wave)
    try:
        r.test(hdl_toplevel="ptimer", test_module=test.stem, build_dir=d / "c", test_dir=d, results_xml=str(d / "results.xml"), waves=wave, seed=1)
    except SystemExit:
        pass                                           # 有测试没通过。通过与否看 results.xml：vvp 退出时的返回值不可靠
    try:
        total, failed = get_results(d / "results.xml")
    except (OSError, RuntimeError) as exc:
        print(f"FAIL  cocotb 没有留下结果：{exc}")
        return 3
    print(f"{'PASS' if total and not failed else 'FAIL'}  {test.stem}：{total} 个测试，{failed} 个没有通过")
    return 0 if total and not failed else 1


def run_sby(b: Bench, d: Path, limit: float, env: dict, wave: bool) -> Verdict:
    for p in b.path.parent.iterdir():                  # .sby 里写的是文件名，所以把同一个文件夹里的文件都放到它旁边
        if p.is_file() and p.name != "ptimer.sv":
            shutil.copyfile(p, d / p.name)
    rc, out = sh(["sby", "-f", b.path.name], d, limit, env)
    done = re.findall(r"DONE \((\w+)", out)
    if "FAIL" in done:
        return Verdict("fail", out)
    if rc == 0 and done and set(done) == {"PASS"}:
        return Verdict("pass", out)
    if "ERROR" in done or not done and rc is not None:
        return Verdict("broken", out)
    return Verdict("none", out + ("\n（超时，求解器没有给出结论）" if rc is None else "\n（求解器没有给出结论）"))


def folder(b: Bench, no: str) -> Path:
    return WORK / b.path.stem / no


def run(b: Bench, no: str, dut: Path, limit: float, env: dict, wave: bool = False) -> Verdict:
    d = folder(b, no)
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    shutil.copyfile(dut, d / "ptimer.sv")
    v = {"cocotb": run_cocotb, "sby": run_sby}.get(b.kind, run_sv)(b, d, limit, env, wave)
    (d / "log.txt").write_text(v.text, encoding="utf-8")
    return v


# ───────────────────────────── 找出测试台，打分 ─────────────────────────────
def discover(paths: list[str]) -> list[Bench]:
    out = []
    for s in paths:
        p = Path(s).resolve()
        if not p.exists():
            sys.exit(f"没有这个文件或文件夹：{s}")
        for f in sorted(p.iterdir()) if p.is_dir() else [p]:
            if f.suffix == ".sv" and f.name.startswith("tb_"):
                head = f.read_text(encoding="utf-8")
                out.append(Bench("verilator" if re.search(r"//\s*仿真器\s*[：:]\s*verilator", head, re.I) else "icarus", f))
            elif f.suffix == ".py" and f.name.startswith("test_"):
                out.append(Bench("cocotb", f))
            elif f.suffix == ".sby":
                out.append(Bench("sby", f))
    return out


def short(text: str) -> str:
    """去掉路径里的课程目录，读起来短一些。"""
    return text.replace(str(WORK) + "/", "").replace(str(HERE) + "/", "").replace(str(HERE.parents[1]) + "/", "")


def advice(good: list[Verdict], limit: float) -> str:
    """正确的设计没有放行：是误报，还是测试台自己有毛病？"""
    states = [v.state for v in good]
    if states == ["pass", "broken"]:
        return "只在乙上跑不起来：多半引用了设计内部的信号。两份正确的设计内部没有一个同名的信号，测试台只能看端口"
    if "broken" in states:
        return "测试台自己跑不起来，先照上面的报错改好"
    if "fail" in states:
        return "把正确的设计判成了错的。对照规格书，看看是哪一条理解错了"
    if "hang" in states:
        return f"正确的设计在 {limit:g} s 里没有跑完。缩短测试，或者看看是不是停不下来"
    if "mute" in states:
        return "跑完了，却没有打印 PASS。裁判只认这一行，全部检查通过以后要打印它"
    return "求解器在时限里没有给出结论。减小 depth，或者换一个引擎"


def try_one(benches: list[Bench], no: str, limit: float, env: dict) -> int:
    dut = dict(GOOD + BAD).get(no)
    if dut is None:
        sys.exit(f"没有 {no} 号。有：{' '.join(n for n, _ in GOOD + BAD)}")
    if len(benches) != 1:
        sys.exit("试跑只能用一份测试台，用 TB= 指明是哪一份，例如 make try V=07 TB=ex/bughunt/tb_hunt.sv")
    v = run(benches[0], no, dut, limit, env, wave=True)
    text = short(v.text).rstrip()
    print(text if v.state != "hang" else text[-3000:] + f"\n（{limit:g} s 还没有跑完，已停止）")
    d = folder(benches[0], no)
    waves = sorted([p for p in d.rglob("*") if p.suffix in (".vcd", ".fst")], key=lambda p: p.stat().st_mtime)
    named = re.findall(r"counterexample trace: (\S+\.vcd)", v.text)      # 形式验证会留下好几份波形，要的是反例，不是 cover 找到的例子
    if named:
        waves = [d / named[-1]]
    if waves:
        for old in (HERE / "build").glob("try.*"):
            old.unlink()
        shutil.copyfile(waves[-1], HERE / "build" / f"try{waves[-1].suffix}")
        print(f"波形：build/try{waves[-1].suffix}" + (f"（{'反例' if named else 'cover 的例子'}，来自 {waves[-1].relative_to(d)}）" if benches[0].kind == "sby" else ""))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("bench", nargs="*", help="测试台文件，或者放测试台的文件夹")
    ap.add_argument("--try", dest="one", default="", metavar="编号", help="只在一个版本上跑，打印全部输出")
    ap.add_argument("--need", type=int, default=10, help="抓住几个算过关（默认 10）")
    ap.add_argument("--timeout", type=float, default=LIMIT, help="每个版本最多跑多少秒（默认 60；.sby 是它的 5 倍）")
    ap.add_argument("--dut", action="append", default=[], metavar="文件", help="再加一个你自己写的错误版本（可以写几次），不计入 12 个")
    ap.add_argument("--plus", default="", metavar="'+a +b=1'", help="传给 SystemVerilog 测试台的运行参数")
    ap.add_argument("-j", type=int, default=3, help="同时跑几个（默认 3）")
    ap.add_argument("--cocotb-child", default="", help=argparse.SUPPRESS)
    ap.add_argument("--wave", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.cocotb_child:
        return cocotb_child(Path(a.cocotb_child), a.wave)
    PLUS.extend(a.plus.split())
    env = tool_env()
    benches = discover(a.bench or ["ex/bughunt"])
    if not benches:
        print("FAIL  bughunt：没有找到测试台。文件名要像 tb_名字.sv、test_名字.py 或 名字.sby")
        return 1
    limit = {b.path: a.timeout * (5 if b.kind == "sby" else 1) for b in benches}
    if a.one:
        return try_one(benches, a.one, 3 * limit[benches[0].path], env)            # 试跑不计分，又要写波形，多给些时间

    extra = [(Path(p).stem, Path(p).resolve()) for p in a.dut]
    numbers = {n for n, _ in BAD}
    caught: set[str] = set()
    alarm = ""
    with cf.ThreadPoolExecutor(a.j) as pool:
        for b in benches:
            t0 = time.time()
            print(f"{short(str(b.path))}（{b.tag}）", flush=True)
            good = list(pool.map(lambda v: run(b, *v, limit[b.path], env), GOOD))
            words = {"pass": "放行", "fail": "误报", "hang": "超时", "mute": "没有打印 PASS", "none": "没有结论", "broken": "跑不起来"}
            print("  正确的设计   " + "   ".join(f"{who} {words[v.state]}" for who, v in zip("甲乙", good)))
            wrong = [(who, v, no) for who, v, (no, _) in zip("甲乙", good, GOOD) if v.state != "pass"]
            if wrong:
                alarm = advice(good, limit[b.path])
                who, v, no = wrong[0]
                print(f"    你的测试台对{who}说：{short(v.why)}")
                print(f"    完整的输出在 {short(str(HERE / 'build'))}/judge/{b.path.stem}/{no}/log.txt")
                continue
            res = dict(zip([n for n, _ in BAD + extra], pool.map(lambda v: run(b, *v, limit[b.path], env), BAD + extra)))
            hit = {n for n, v in res.items() if v.state in ("fail", "hang", "mute")}
            line = [f"{n} {'✓' if n in hit else '·'}" for n, _ in BAD]
            print("  错误的版本   " + "  ".join(line[:6]) + "\n               " + "  ".join(line[6:]))
            for n, _ in extra:
                print(f"  你加的 {n}：{'抓住了' if n in hit else '漏掉了'}")
            slow = [n for n in sorted(hit) if res[n].state == "hang"]
            odd = [n for n in sorted(res) if res[n].state in ("none", "broken")]
            print(f"  抓住 {len(hit & numbers)} / {len(BAD)}，用时 {time.time() - t0:.0f} s"
                  + (f"；其中 {' '.join(slow)} 是超时没跑完" if slow else "") + (f"；{' '.join(odd)} 没有结论" if odd else ""), flush=True)
            caught |= hit & numbers
    if alarm:
        print(f"\n总分 0 / {len(BAD)}。{alarm}")
        print("FAIL  bughunt：没有放行正确的设计")
        return 1
    left = sorted(numbers - caught)
    print(f"\n总分 {len(caught)} / {len(BAD)}" + (f"，漏掉 {' '.join(left)}" if left else ""))
    if len(caught) < a.need:
        print(f"FAIL  bughunt：抓住 {a.need} 个才算过关，还差 {a.need - len(caught)} 个")
        return 1
    print("PASS  bughunt：正确的设计全部放行，" + ("12 个错误版本一个不漏" if not left else f"抓住了 {len(caught)} 个错误版本"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
