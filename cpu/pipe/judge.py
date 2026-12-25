#!/usr/bin/env python3
"""检查流水线两章的练习（make ex-名字 调用）。用法：python3 -B judge.py 名字 ex|sol

每一项都拿真实的仿真结果来比，不存标准答案（除了 slow 的两句结论）。通过时最后一行以 PASS 开头，退出码 0。
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import rvasm  # noqa: E402
import rvsim  # noqa: E402
from env import tool_env  # noqa: E402

NAIVE = ["FORWARD=0", "STALL=0", "FLUSH=0"]


def make(*args: str) -> tuple[int, str]:
    p = subprocess.run(["make", "-s", *args], cwd=HERE, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def fail(why: str) -> int:
    print(f"FAIL  {why}")
    return 1


def need(ok: bool, why: str) -> None:
    if not ok:
        sys.exit(fail(why))


def ledger(prog: str, *args: str) -> dict:
    rc, out = make("cpi", f"CPIPROGS={prog}", "CPIFLAGS=--json", *args)
    need(rc == 0 and "[" in out, f"{prog} 没有跑完：\n{out[-600:]}")
    return json.loads(out[out.index("["):].split("\n")[0])[0]


def answers(path: Path) -> dict[str, str]:
    """“名字 = 值”，一行一个；名字里的空格不计较。"""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0]
        if "=" in line:
            k, _, v = line.rpartition("=")
            out[re.sub(r"\s+", "", k)] = {"停顿": "stall"}.get(v.strip(), v.strip())
    return out


def compare(got: dict[str, str], want: dict[str, object]) -> int:
    bad = 0
    for k, w in want.items():
        g = got.get(re.sub(r"\s+", "", k))
        if g is None or g in ("", "?", "？"):
            bad += fail(f"{k}：还没有填")
        elif g != str(w):
            bad += fail(f"{k}：填的是 {g}，和仿真对不上")
    return bad


# ───────────────────────── 上篇 ─────────────────────────
def nops(d: str) -> int:
    path = HERE / d / "nops.s"
    words, ref = (sorted(w for w in rvasm.assemble(p.read_text(encoding="utf-8")).words if w != 0x13) for p in (path, HERE / "sol/nops.s"))
    sim = rvsim.Sim()
    sim.load_words(rvasm.assemble(path.read_text(encoding="utf-8")).words)
    sim.run(10000)
    need(sim.x[5:8] == [3, 4, 7] and sim.x[28] == 28 and sim.x[10] == 30, "程序本身变了：在模拟器上 t0、t1、t2、t3、a0 应当是 3、4、7、28、30")
    need(words == ref, "指令变了：只许插入 nop，别的指令不能增减，也不能改写")
    rc, out = make("run-nops", f"SRC={path}", *NAIVE)
    m = re.search(r"共 (\d+) 个周期，(\d+) 条指令", out)
    if rc or not m:
        print("\n".join(t for t in out.split("\n") if t.startswith("FAIL")))
        return fail("朴素的流水线上结果不对：还有指令读得太早")
    n = int(m.group(2)) - 6
    print(f"结果对了，垫了 {n} 条 nop，共 {m.group(1)} 个周期")
    if n > 9:
        return fail("还能更少：最少 9 条")
    print("PASS  nops")
    return 0


def chart(d: str) -> int:
    rc, out = make("pipe-hz_data", "VIEW=--json", *NAIVE)
    need(rc == 0, out[-400:])
    v = json.loads(out)
    rows = {r["pc"]: {s: int(t) for t, s in r["stages"].items()} for r in v["rows"]}
    want = {"li t0, 5 的 WB": rows[0x10]["WB"], **{f"addi t{k}, t0, {k} 的 ID": rows[0x10 + 4 * k]["ID"] for k in range(1, 5)}, "整个程序的周期数": v["cycles"]}
    if compare(answers(HERE / d / "chart.txt"), want):
        return 1
    print("PASS  chart：六个数都和仿真一致")
    return 0


def carry(d: str) -> int:
    f = f"DUT={d}/carry/core_pipe__carry.sv"
    for target in ("cosim-all", "rvtests", "random"):
        rc, out = make(target, f)
        lines = [t for t in out.split("\n") if re.match(r"FAIL|      (模拟器|处理器)", t)]
        if rc:
            print("\n".join(lines[:6]))
            return fail(f"make {target} {f} 没有通过")
        print(f"make {target}：通过")
    print("PASS  carry")
    return 0


class Insn:
    """nopper 看到的一条指令：text 原文，reads 要读的寄存器编号（集合，不含 x0），writes 写的寄存器编号（不写就是 0），jumps 是不是分支或跳转。"""
    def __init__(self, text: str, symbols: dict[str, int]):
        self.text = text
        i = rvsim.decode(rvasm.encode_one(text, 0, symbols))
        kind = rvsim.INSNS[i.name][0]
        self.reads = {getattr(i, f) for f in {"R": ("rs1", "rs2"), "S": ("rs1", "rs2"), "B": ("rs1", "rs2"), "I": ("rs1",), "SH": ("rs1",), "L": ("rs1",)}.get(kind, ())} - {0}
        self.writes = i.rd if kind in ("R", "I", "SH", "L", "U", "J") else 0
        self.jumps = kind in ("B", "J") or i.name == "jalr"

    def __repr__(self) -> str:
        return self.text


def parse(text: str) -> tuple[list, str]:
    """汇编源文件 → (标号和指令的列表, .data 往后的原文)。标号是字符串，例如 "loop:"。"""
    code, sep, data = text.partition(".data")
    lines = []
    for line in code.splitlines():
        line = line.split("#", 1)[0].strip()
        while (m := re.match(r"(\w+):\s*(.*)$", line)):
            lines.append(m.group(1) + ":")
            line = m.group(2)
        if line:
            lines.append(line)
    symbols = {m: 0 for m in re.findall(r"^\s*(\w+):", text, re.M)}
    return [t if t.endswith(":") else Insn(t, symbols) for t in lines], sep + data


def nopper(d: str) -> int:
    path = HERE / d / "nopper.py"
    spec = importlib.util.spec_from_file_location("nopper", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out_dir = HERE / "build"
    out_dir.mkdir(exist_ok=True)
    #  程序: 最多可以垫几条（比参考答案稍宽；每条指令后面都垫三条是过不去的）
    limit = {"sum": 9, "fib": 10, "call": 18, "np_nest": 15, "np_mem": 20, "np_ret": 9}
    for name, most in limit.items():
        src = next(p for p in (HERE / f"prog/{name}.s", ROOT / f"cpu/prog/{name}.s") if p.exists())
        prog, data = parse(src.read_text(encoding="utf-8"))
        padded = mod.pad(list(prog))
        need([x for x in padded if x != "nop"] == prog, f"{name}：除了插入 \"nop\"，标号和别的指令不能增减、不能换次序")
        text = "\n".join(x if isinstance(x, str) and x.endswith(":") else f"        {x}" for x in padded)
        made = out_dir / f"pad_{name}.s"
        made.write_text(text + "\n        " + data + "\n", encoding="utf-8")
        rc, out = make(f"run-pad_{name}", f"SRC={made}", *NAIVE)
        n = len(padded) - len(prog)
        if rc:
            print("\n".join(t for t in out.split("\n") if t.startswith("FAIL"))[:400])
            return fail(f"{name}：垫了 {n} 条 nop，在朴素的流水线上还是算错。垫好的程序在 build/pad_{name}.s")
        if n > most:
            return fail(f"{name}：结果对了，但垫了 {n} 条 nop，用不了这么多（最多 {most} 条）")
        print(f"{name:<8} 垫了 {n:>2} 条 nop，结果正确")
    print("PASS  nopper")
    return 0


# ───────────────────────── 下篇 ─────────────────────────
def ledger_ex(d: str) -> int:
    want = {}
    for prog in ("call", "max"):
        r = ledger(prog)
        want |= {f"{prog} 执行的指令": r["insns"], f"{prog} stall": r["stalls"], f"{prog} 改向": r["redirects"], f"{prog} 周期": r["cycles"]}
    if compare(answers(HERE / d / "ledger.txt"), want):
        return 1
    print("PASS  ledger：八个数都和仿真一致")
    return 0


def slow(d: str) -> int:
    extra = {b: ledger(p, f"BUG=core_pipe__{b}")["cycles"] - ledger(p)["cycles"] for b, p in (("slow1", "mem"), ("slow2", "branch"))}
    want = {"slow1 多花的周期属于": "stall", "slow1 由哪类指令引起": "取数", "slow1 在 mem 上多用几个周期": extra["slow1"],
            "slow2 多花的周期属于": "改向", "slow2 由哪类指令引起": "分支", "slow2 在 branch 上多用几个周期": extra["slow2"]}
    if compare(answers(HERE / d / "slow.txt"), want):
        return 1
    print("PASS  slow")
    return 0


def sched(d: str) -> int:
    path = HERE / d / "sched.s"                                 # 参考答案用的就是原来那些指令，拿它当“一条不多、一条不少”的标准
    words, ref = (sorted(rvasm.assemble(p.read_text(encoding="utf-8")).words) for p in (path, HERE / "sol/sched.s"))
    sim = rvsim.Sim()
    sim.load_words(rvasm.assemble(path.read_text(encoding="utf-8")).words)
    sim.run(10000)
    v = 4 * 15
    need(sim.x[10] == 95 and [sim.read(v + 4 * k, 4) for k in (4, 5, 6)] == [30, 40, 25], "结果变了：a0 应当是 95，v 里最后三个字应当是 30、40、25")
    need(words == ref, "指令变了：只许调整先后，不许增减，也不许改写")
    r = ledger("sched", f"SRC={path}")
    print(f"{r['insns']} 条指令，{r['cycles']} 个周期，stall {r['stalls']} 次")
    if r["stalls"]:
        return fail("还有 stall：找出哪条取数指令的后面紧跟着要用它的人")
    print("PASS  sched")
    return 0


def knobs(d: str) -> int:
    text = " ".join(t for t in (HERE / d / "knobs.txt").read_text(encoding="utf-8").splitlines() if t.strip() and not t.strip().startswith("#")).strip()
    need(not re.search(r"--(run|emit|vvp|out|count|seed|len)\b|-o\b", text), "只许拧旋钮，程序的个数、长度和种子不能改")
    flags = f"GENFLAGS={text}"
    rc, out = make("random", flags)
    need(rc == 0, f"正确的处理器被冤枉了（或者旋钮写错了）：\n{out[-500:]}")
    print(out.strip().split("\n")[-1])
    rc, out = make("random", "BUG=core_pipe__fwdx0", flags)
    if rc == 0:
        return fail(f"旋钮 {text or '（没有）'}：20 个程序跑完，错误 G 还是漏过去了")
    m = re.search(r"(种子 \d+：第 \d+ 条)指令不一致", out)
    need(m is not None, out[-400:])
    print(f"错误 G 被抓住了：{m.group(1)}\nPASS  knobs")
    return 0


def memfwd(d: str) -> int:
    f = f"DUT={d}/memfwd/core_pipe__memfwd.sv"
    for prog, most in (("copy", 32), ("hz_load", 1)):
        rc, out = make("cosim-" + prog, f)
        need(rc == 0, f"{prog} 算错了：\n" + "\n".join(t for t in out.split("\n") if re.match(r"FAIL|      (模拟器|处理器)", t)))
        r = ledger(prog, f)
        print(f"{prog}：stall {r['stalls']} 次，{r['cycles']} 个周期")
        if r["stalls"] > most:
            return fail(f"{prog} stall {r['stalls']} 次，应当不超过 {most} 次：存数指令要写的那个值，可以晚一个周期再拿")
    for target in (["cosim-all"], ["rvtests"], ["random", "N=60", "GENFLAGS=--near 0.8 --mix load=25,store=25"], ["fv", "DEPTH=9"]):
        rc, out = make(*target, f)
        if rc:
            print("\n".join(t for t in out.split("\n") if re.match(r"FAIL|      (模拟器|处理器|反例|重现)", t))[:900])
            return fail(f"make {' '.join(target)} {f} 没有通过")
        print("通过：" + out.strip().split("\n")[-1])
    print("PASS  memfwd")
    return 0


ALL = {"nops": nops, "chart": chart, "carry": carry, "nopper": nopper, "ledger": ledger_ex, "slow": slow, "sched": sched, "knobs": knobs, "memfwd": memfwd}
if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ALL:
        sys.exit(__doc__)
    sys.exit(ALL[sys.argv[1]](sys.argv[2]))
