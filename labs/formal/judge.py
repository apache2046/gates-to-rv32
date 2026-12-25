"""五道练习的裁判。每一道都同时试正确的设计和有错的设计：前面的必须通过，后面的必须抓住。

    python3 -B judge.py seq101_fv ex        检查 ex/seq101_fv.sv（sol 就是检查参考答案）
"""
from __future__ import annotations

import difflib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
lines: list[str] = []
bad = 0


def say(ok: bool, text: str) -> None:
    global bad
    bad += not ok
    print(f"  {'✓' if ok else '✗'} {text}", flush=True)


def sh(cmd: list[str], cwd: Path = HERE) -> str:
    return subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout.decode("utf-8", "replace")


def sby(tag: str, top: str, files: list[tuple[str, str]], mode: str, depth: int, engine: str = "smtbmc yices", slang: bool = False) -> tuple[str, str]:
    """跑一次 sby，返回（PASS / FAIL / UNKNOWN / ERROR，哪条断言在第几步失败）。files 是 [(用什么名字, 从哪里来)]"""
    d = HERE / "build" / "judge" / tag
    d.mkdir(parents=True, exist_ok=True)
    names = " ".join(n for n, _ in files)
    read = f"read_slang -D FORMAL --no-synthesis-define --top {top} {names}" if slang else f"read_verilog -formal -sv {names}"
    (d / "x.sby").write_text(f"[options]\nmode {mode}\ndepth {depth}\n[engines]\n{engine}\n[script]\n{read}\nprep -top {top}\n[files]\n"
                             + "".join(f"{n} {HERE / p}\n" for n, p in files))
    out = sh(["sby", "-f", "x.sby"], d)
    m = re.search(r"DONE \((\w+)", out)
    if not m or m.group(1) == "ERROR":
        e = re.search(r"^.*(ERROR|error:).*$", out, re.M)
        return "ERROR", re.sub(r"^SBY *[0-9:]* *\[\S+\] *", "", e.group(0)) if e else out[-600:]
    f = re.search(r"failed assertion (\S+) at \S+(?: step (\d+))?", out)
    where = f.group(1).split(".")[-1] + (f"，第 {f.group(2)} 步" if f.group(2) else "") if f else ""
    return m.group(1), where


def seq101(mine: str) -> None:
    top = [("dut.sv", "seq101.sv"), ("fv.sv", mine)]
    got, where = sby("seq_good", "seq101_fv", top, "prove", 6)
    say(got == "PASS", "正确的检测器：" + {"PASS": "证明成立", "UNKNOWN": "归纳没有成功，" + where, "FAIL": "被你的断言冤枉了，" + where}.get(got, where))
    for dut, what in (("bugs/seq101_back.sv", "重叠的 1 0 1 会漏掉"), ("bugs/seq101_loose.sv", "1 0 0 1 也会亮")):
        got, where = sby("seq_" + Path(dut).stem, "seq101_fv", [("dut.sv", dut), ("fv.sv", mine)], "bmc", 12)
        say(got == "FAIL", f"有错的检测器（{what}）：{'抓住了，' + where if got == 'FAIL' else '放过去了'}")


def rr(mine: str) -> None:
    def files(dut: str):
        return [("arb.sv", dut), ("fv.sv", mine)]
    got, where = sby("rr_good", "rr_fair", files("arb_rr.sv"), "bmc", 16)
    say(got == "PASS", "轮流的仲裁器：" + {"PASS": "16 步之内没有问题", "FAIL": "被你的断言冤枉了，" + where}.get(got, where))
    for dut, what in (("bugs/arb_fixed.sv", "总是编号小的优先"), ("bugs/arb_sticky.sv", "上次中选的还排在最前"), ("bugs/arb_extra.sv", "每一圈让 0 号多走一次")):
        got, where = sby("rr_" + Path(dut).stem, "rr_fair", files(dut), "bmc", 16)
        say(got == "FAIL", f"{what}：{'抓住了，' + where if got == 'FAIL' else '放过去了' if got == 'PASS' else where}")
    if not bad:
        got, _ = sby("rr_ever", "rr_fair", files("arb_rr.sv"), "prove", 16, "abc pdr")
        print(f"    顺便用 abc pdr 试一试“永远”：{'也证明成立' if got == 'PASS' else got}")


def skid(mine: str) -> None:
    def n_assume(p: str) -> int:
        return len(re.findall(r"\bassume\b", re.sub(r"//.*", "", (HERE / p).read_text(encoding="utf-8"))))
    say(n_assume(mine) == 1, f"assume 有 {n_assume(mine)} 处（应当只有复位那一处）")

    def files(dut: str):
        return [("dut.sv", dut), ("fv.sv", mine)]
    got, where = sby("skid_good", "skid_fv", files("skid2.sv"), "prove", 3, slang=True)
    say(got == "PASS", "正确的 skid2：" + {"PASS": "归纳证明成立", "UNKNOWN": "归纳还是没有成功，停在 " + where, "FAIL": "你的断言本身不成立，" + where}.get(got, where))
    for dut, what in (("bugs/skid2_lost.sv", "备用格里的会丢"), ("bugs/skid2_swap.sv", "后来的插到了前面")):
        got, where = sby("skid_" + Path(dut).stem, "skid_fv", files(dut), "bmc", 10, slang=True)
        say(got == "FAIL", f"{what}：{'抓住了，' + where if got == 'FAIL' else '放过去了' if got == 'PASS' else where}")


def cex(mine: str) -> None:
    for dut, want, what in (("fifo.sv", "没有发现错误", "正确的 FIFO"), ("bugs/fifo_elseif.sv", "发现错误", "fifo_elseif")):
        vvp = f"build/judge_{Path(dut).stem}.vvp"
        log = sh(["iverilog", "-g2012", "-s", "cex2tb", "-o", vvp, dut, mine])
        if "error" in log:
            say(False, log.strip())
            return
        m = re.search(r"^RESULT (.+?)，用了 (\d+) 个周期", sh(["vvp", "-n", vvp]), re.M)
        got, n = (m.group(1), int(m.group(2))) if m else ("没有跑完", 0)
        say(got == want, f"{what}：{got}，用了 {n} 个周期")
        if want == "发现错误" and got == want:
            say(n <= 4, f"反例有多短，测试就有多短：{n} 个周期（不超过 4 个）")


def places(mine: str) -> int:
    """和正确的 fifo.sv 比，改动集中在几处。注释和空格不算。"""
    code = [[re.sub(r"\s+", " ", re.sub(r"//.*", "", t)).strip() for t in (HERE / p).read_text(encoding="utf-8").split("\n")] for p in ("fifo.sv", mine)]
    a, b = [[t for t in lines if t] for lines in code]
    return sum(op[0] != "equal" for op in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes())


def mutant(mine: str) -> None:
    n = places(mine)
    say(n == 1, "只改了一处" if n == 1 else "还没有改" if n == 0 else f"改了 {n} 处，只许改一处")
    lint = sh(["verilator", "--lint-only", "-Wall", "-Wno-DECLFILENAME", "-Wno-UNUSEDSIGNAL", "--quiet", "--top-module", "fifo", mine])
    say(not lint.strip(), "静态检查" + ("没有意见" if not lint.strip() else "：" + lint.strip().split("\n")[0]))
    log = sh(["iverilog", "-g2012", "-s", "tb_random", "-o", "build/judge_mutant.vvp", mine, "tb_random.sv"])
    if "error" in log:
        say(False, log.strip())
        return
    ok = [s for s in range(1, 11) if "PASS  random" in sh(["vvp", "-n", "build/judge_mutant.vvp", f"+seed={s}"])]
    say(len(ok) == 10, f"随机测试：10 个种子里 {len(ok)} 个通过" + ("" if len(ok) == 10 else "，这个错太明显了"))
    got, where = sby("mutant", "fifo_fv", [("dut.sv", mine), ("chk.sv", "fifo_chk.sv"), ("fv.sv", "fifo_fv.sv")], "bmc", 12)
    say(got == "FAIL", f"有界检查：{'找到反例，' + where if got == 'FAIL' else '12 步之内没有找到，这还是一个正确的 FIFO' if got == 'PASS' else where}")


def main() -> int:
    name, where = sys.argv[1:3]
    (HERE / "build").mkdir(exist_ok=True)
    {"seq101_fv": seq101, "rr_fair": rr, "skid_fv": skid, "cex2tb": cex, "mutant": mutant}[name](f"{where}/{name}.sv")
    print(f"FAIL  {name}：{bad} 项不对" if bad else f"PASS  {name}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
