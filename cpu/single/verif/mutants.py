"""给测试打分：往处理器里埋几百处错误，一次只让一处生效，看哪几种测试抓得住（make mutants 调用）。

  1. Yosys 的 mutate 命令在网表里挑 N 个位置，每处改一位：取反，固定成 0 或 1，或者和另一位混在一起。
     退休口自己的逻辑不改：它不参与执行，改了说明不了处理器的问题。
  2. 全部错误编进同一份网表，用一个编号选哪一处生效，所以 Verilator 只编译一次。
  3. 每一处错误，每一种测试各跑一遍。
  4. 哪一种都没有抓住的，先问它到底改没改行为：和没有错误的那份逐位比较（ABC 的等价检查）。
     处处相同的，谁也抓不住，不算漏。
  5. 确实不同的，再交给形式验证。它给出反例，说明测试有盲区；它也没有意见，说明没有一条断言问到这里。

用法：python3 verif/mutants.py --files "a.sv …" [--n 300] [--seed 1] [--jobs 2] [--json]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

B = Path("build/mut")
TB = "../tb"
SIM = str(B / "v/sim")
# 名字，用哪几批程序，怎样核对
METHODS = [
    ("10 个示例程序，只比停机状态", ["examples"], ["--final"]),
    ("41 个官方测试，只看自检", ["official"], ["--tests", "--free"]),
    ("41 个官方测试，逐条核对", ["official"], ["--tests"]),
    ("20 个随机程序，逐条核对", ["rand20"], []),
    ("200 个随机程序，逐条核对", ["rand20", "rand180"], []),
    ("再加 50 个 --wide 程序", ["rand20", "rand180", "wide"], []),
]


def sh(cmd: list[str], what: str) -> str:
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=tool_env())
    if p.returncode:
        sys.exit(f"FAIL  {what}\n{p.stdout[-2500:]}")
    return p.stdout


def packages(files: str) -> list[str]:
    return [f for f in files.split() if f.endswith("_pkg.sv")]


# ─────────────── 埋错误，准备程序 ───────────────
def build(files: str, n: int, seed: int) -> list[dict]:
    """埋错误、编译。返回每一处错误的编号、改法和在源文件里的位置。"""
    # opt_expr -mux_undef 先把 x 化简掉：仿真把 x 当成 0，求解器两种都试，留着它，两边看到的就不是同一份电路
    script = (f"read_verilog -sv {files}; hierarchy -check -top core_single; proc; flatten; "
              f"opt_expr -mux_undef; opt_clean; design -save full; "
              f"delete -output core_single/w:ret; opt_clean -purge; "
              f"mutate -list {n} -seed {seed} -ctrl mutsel 10 1 -o {B}/list.txt; "
              f"design -load full; script {B}/list.txt; opt_clean; write_verilog -noattr {B}/core.v")
    sh(["yosys", "-q", "-p", script], "埋错误")
    if re.search(r"'[hb][0-9a-f_]*x", (B / "core.v").read_text()):
        sys.exit("FAIL  网表里还有 x")
    out = []
    for line in (B / "list.txt").read_text().splitlines():
        if line.startswith("mutate"):
            src = re.findall(r"-src (\S+?):(\d+)", line)
            out.append({"id": int(re.search(r"-ctrl mutsel 10 (\d+)", line).group(1)),
                        "mode": re.search(r"-mode (\S+)", line).group(1),
                        "src": [f"{Path(f).name}:{ln}" for f, ln in src]})
    sh(["verilator", "--cc", "--exe", "--build", "-O3", "--x-assign", "fast", "--x-initial", "fast", "--noassert",
        "-Wno-lint", "-Wno-style", "-Wno-fatal", "-DCORE=core_mut", "--top-module", "machine",
        "-Mdir", str(B / "v"), "-o", "sim", *packages(files), str(B / "core.v"), "verif/core_mut.sv", f"{TB}/machine.sv",
        str(Path(f"{TB}/sim_main.cpp").resolve()), str(ROOT / "iss/build/libiss.a"),
        "-CFLAGS", f"-std=c++17 -O2 -I{ROOT}/iss"], "编译")
    return out


def programs() -> dict[str, list[str]]:
    tools = ROOT / "tools"
    for name in "sum fib li bytes call hello arith mem branch jump".split():
        sh([sys.executable, "-B", str(tools / "rvasm.py"), f"../prog/{name}.s", "-o", str(B / f"p_{name}.hex")], "汇编")

    def rand(name: str, count: int, *more: str) -> list[str]:
        sh([sys.executable, "-B", str(tools / "rvgen.py"), "--emit", str(B / name), "--count", str(count), "--seed", "1",
            *more], "生成随机程序")
        return [str(B / name / f"r{s}.hex") for s in range(1, count + 1)]
    r = rand("rand", 200)
    official = sorted((ROOT / "cpu/tests/hex/small/rv32ui").glob("*.hex"))
    return {"examples": [str(p) for p in sorted(B.glob("p_*.hex"))],
            "official": [str(p) for p in official if p.stem != "ma_data"],
            "rand20": r[:20], "rand180": r[20:], "wide": rand("wide", 50, "--wide")}


# ─────────────── 没有抓住的，到底改没改行为 ───────────────
def gates(k: int, files: str, out: Path) -> Path:
    """第 k 处错误生效的处理器，套上 seen.sv 那层外壳，拆成与门和触发器。"""
    sh(["yosys", "-q", "-p", f"read_verilog -sv -DMUTSEL={k} {' '.join(packages(files))} {B}/core.v "
        "verif/core_mut.sv verif/seen.sv; hierarchy -top seen; proc; flatten; memory -nomap; memory_map; dffunmap; "
        f"setattr -set keep 1 t:$dff; techmap; abc -g AND; write_blif {out}"], "拆成门")
    return out


def differs(k: int, files: str) -> str:
    """和没有错误的那份比较。触发器里原来是什么、来的是什么指令、读到什么数，全部任意，两份相同。
    输出和触发器的下一个值处处相同，就返回空串；否则返回第一个不同的叫什么。"""
    good, bad = B / "good.blif", gates(k, files, B / f"gates{k}.blif")
    said = sh(["yosys-abc", "-c", f"cec -n {good} {bad}"], "等价检查")
    bad.unlink()
    if "Networks are equivalent" in said:
        return ""
    kind, no = re.search(r"Output (po|li)(\d+):", said).groups()   # 第几个输出（po），或者第几个触发器（li）
    text = good.read_text().replace("\\\n", " ")
    if kind == "po":
        names = re.search(r"^\.outputs (.*)$", text, re.M).group(1).split()
    else:
        names = re.findall(r"^\.latch \S+ (\S+)", text, re.M)
    return names[int(no)]


def solver(k: int, files: str) -> str:
    """形式验证对第 k 处错误怎么说：违反了哪条断言；空串是没有意见。"""
    p = subprocess.run([sys.executable, "-B", f"{TB}/fv.py", "--engine", "abc bmc3", "--name", "fv_mutant",
                        "--files", " ".join([*packages(files), str(B / "core.v"), "verif/core_mut.sv"]),
                        "--defs", f"-DCORE=core_mut -DMUTSEL={k}"],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=tool_env())
    if p.returncode == 0:
        return ""
    m = re.search(r"断言 (\S+?)（", p.stdout)
    if not m:
        sys.exit(p.stdout)
    return m.group(1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--files", required=True)
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    B.mkdir(parents=True, exist_ok=True)
    muts, progs = build(a.files, a.n, a.seed), programs()

    def caught(k: int) -> list[str]:
        """第 k 处错误，哪几种测试抓得住。同一批程序只跑一次；前面一批已经抓住了，后面的就不必跑。"""
        done = {}

        def fails(batch: str, flags: list[str]) -> bool:
            if (batch, *flags) not in done:
                cmd = [SIM, "--isa", "rv32i", "--quiet", "--max", "5000", *flags, f"+mut={k}", *progs[batch]]
                done[(batch, *flags)] = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0
            return done[(batch, *flags)]
        return [name for name, batches, flags in METHODS if any(fails(b, flags) for b in batches)]

    gates(0, a.files, B / "good.blif")
    if caught(0) or differs(0, a.files) or solver(0, a.files):    # 0 号没有错误：哪一种检查都不许误报
        sys.exit("FAIL  没有错误的处理器也被判为有错")
    with ThreadPoolExecutor(a.jobs) as pool:
        for m, by in zip(muts, pool.map(lambda m: caught(m["id"]), muts)):
            m["by"] = by
        left = [m for m in muts if not m["by"]]
        for m, diff in zip(left, pool.map(lambda m: differs(m["id"], a.files), left)):
            m["diff"] = diff
    for m in left:
        m["fv"] = solver(m["id"], a.files) if m["diff"] else ""
    score = [[name, sum(name in m["by"] for m in muts)] for name, *_ in METHODS]
    if a.json:
        print(json.dumps({"n": len(muts), "score": score, "left": left}, ensure_ascii=False))
        return 0
    print(f"埋了 {len(muts)} 处错误，各种测试抓住多少：")
    for name, k in score:
        print(f"  {k:4d}  {100 * k / len(muts):5.1f}%  {name}")
    changed = [m for m in left if m["diff"]]
    print(f"哪一种都没有抓住的有 {len(left)} 处。和没有错误的处理器逐位比较，"
          f"{len(left) - len(changed)} 处完全相同，改了也看不出来；")
    print(f"另外 {len(changed)} 处确实不同，再问求解器：")
    for m in sorted(changed, key=lambda m: not m["fv"]):
        says = f"找到了反例（{m['fv']}）" if m["fv"] else "没有意见"
        print(f"  第 {m['id']} 处，{' '.join(m['src'][-1:]) or '（没有位置）'}，{m['diff']} 不一样：{says}")
    known = sum(bool(m["fv"]) for m in changed)
    print(f"求解器抓住 {known} 处。它也没有意见的 {len(changed) - known} 处要人来看：是程序永远看不到，还是没有一条断言问到")
    return 0


if __name__ == "__main__":
    sys.exit(main())
