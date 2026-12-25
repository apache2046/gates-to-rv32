#!/usr/bin/env python3
"""检查练习：python3 judge.py 名字 ex|sol        由 Makefile 的 ex-名字 调用

    find      ex/find.txt     找信号：拿你写的信号在真实波形里做的事，和它该做的事比
    cycles    ex/cycles.txt   先算后跑：一小段程序在四颗核上各要多少个周期
    adapter   ex/adapter.sv   把 FemtoRV32 接到测试台上
    tune      ex/tune.txt     只改参数，让 PicoRV32 又快又不超面积
    hunt      ex/hunt.txt     一颗被改坏了一行的 Hazard3：找出那一行，改回来
"""
from __future__ import annotations

import base64
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "tools/book")]
import flow  # noqa: E402
from flow import BUILD, run  # noqa: E402


def answers(path: Path) -> dict[str, str]:
    """答案文件：每行 名字 = 值，# 后面是说明"""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if "=" in line:
            k, _, v = line.partition("=")
            out[k.strip()] = v.strip()
    return out


# ───────────────────────── find ─────────────────────────
def capture(core: str, program: Path) -> tuple[object, list[int]]:
    """跑一个小程序，返回波形，和每个周期里“时钟沿之前”的那个时刻"""
    from wave import Vcd
    vcd = BUILD / f"find_{core}.vcd"
    p = run([flow.build(core), "--vcd", vcd, "--lat", "1", flow.assemble(program)])
    if p.returncode:
        sys.exit(p.stdout)
    w = Vcd(str(vcd))
    rst, clk = w.get("dut.rst"), w.get("dut.clk")
    return w, [t - 1 for t, v in zip(clk.times, clk.vals) if v == "1" and rst.at(t - 1) == "0"]


def number(v: str) -> int:
    return int(v, 2) if set(v) <= {"0", "1"} else -1


def find(where: Path) -> bool:
    ans = answers(where / "find.txt")
    w, ts = capture("vex", HERE / "ex/find.s")
    pc = [number(w.get("dut.ret_pc").at(t)) for t in ts]
    done = [i for i, t in enumerate(ts) if w.get("dut.ret_valid").at(t) == "1"]
    path = [pc[i] for i in done]                                    # 执行过的每一条指令的地址，按次序
    jumps = sum(b != a + 4 for a, b in zip(path, path[1:]))

    def row(name: str) -> list[int]:
        s = w.get(name if name.startswith("dut.") else "dut." + name)
        return [number(s.at(t)) for t in ts]

    def is_commit(v: list[int]) -> str:
        """每执行完一条指令，为 1 恰好一个周期：和退休口只差一个固定的拍数"""
        on = [i for i, x in enumerate(v) if x == 1]
        if set(v) - {0, 1}:
            return "这不是一位的信号"
        for k in range(4):
            if [i + k for i in on][:len(done) - 1] == done[:len(done) - 1]:
                return ""
        return f"它有 {len(on)} 个周期为 1，而执行完的指令有 {len(done)} 条" if len(on) != len(done) else "条数对，可是时刻对不上"

    def is_pc(ahead: int):
        """装着某一级里那条指令的 pc：在它退休之前第 ahead 个有指令走出去的时刻，还看得到它的地址"""
        def check(v: list[int]) -> str:
            seen = [x for i, x in enumerate(v) if i == 0 or x != v[i - 1]]
            if [x for x in seen if x in path][:len(path)] == []:
                return "它的值不是指令的地址"
            hits = sum(p in seen for p in path)
            if hits < len(path):
                return f"执行过的 {len(path)} 条指令里，有 {len(path) - hits} 条的地址没有在它上面出现过"
            lead = [min((i - j for j in range(i, -1, -1) if v[j] == p), default=99) for i, p in zip(done, path)]
            typical = sorted(lead)[len(lead) // 2]
            return "" if typical == ahead else f"它是某条指令的 pc，不过是另一级的：比退休早 {typical} 个周期，要找的那一级早 {ahead} 个周期"
        return check

    def is_jump(v: list[int]) -> str:
        """每跳一次，为 1 一个周期"""
        if set(v) - {0, 1}:
            return "这不是一位的信号"
        n = sum(1 for i, x in enumerate(v) if x == 1 and (i == 0 or v[i - 1] != 1))
        return "" if n == jumps else f"它起来了 {n} 次，而程序改了 {jumps} 次方向"

    roles = [("commit", "一条指令执行完", is_commit), ("pc_execute", "执行级里那条指令的 pc", is_pc(2)), ("jump", "改方向", is_jump)]
    ok = True
    for key, zh, check in roles:
        name = ans.get(key, "")
        if not name:
            why = "还没有填"
        elif "lastStage" in name or "ret_" in name:
            why = "这是留给仿真看的出口，要找的是流水线自己的信号"
        else:
            try:
                why = check(row(name))
            except KeyError:
                why = "波形里没有这个信号。名字要从 u_core 写起，例如 u_core.decode_PC"
        print(f"{'ok  ' if not why else 'FAIL'}  {key:<11}{zh}：{name or '—'}" + (f"。{why}" if why else ""))
        ok &= not why
    return ok


# ───────────────────────── cycles ─────────────────────────
def cycles(where: Path) -> bool:
    import json
    ans, ok = answers(where / "cycles.txt"), True
    prog = flow.assemble(HERE / "ex/cycles.s")
    for core in ("pico", "serv", "ibex", "hazard3"):
        p = run([flow.build(core), "--json", "--lat", "1", prog])
        real = json.loads(p.stdout.splitlines()[0])["region_cycles"]
        try:
            mine = int(ans.get(core, "").replace(",", ""))
        except ValueError:
            print(f"FAIL  {core:<9}还没有填")
            ok = False
            continue
        good = abs(mine - real) <= max(2, real * 0.02)
        far = "" if good else "，你算少了" if mine < real else "，你算多了"
        print(f"{'ok  ' if good else 'FAIL'}  {core:<9}你算的 {mine}" + (f"，跑出来 {real}" if good else f"{far}，差 {abs(mine - real) / real:.0%}"))
        ok &= good
    return ok


# ───────────────────────── adapter ─────────────────────────
def adapter(where: Path) -> bool:
    sim = flow.build("femto", adapter=str(where / "adapter.sv"), tag=f"adapter_{where.name}")
    ok = True
    for opts, zh in ((["--lat", "1"], "latency 1"), (["--lat", "3"], "latency 3"), (["--jitter", "1"], "随机快慢"), (["--jitter", "2"], "随机快慢，另一个种子")):
        good, text = flow.official_tests("femto", sim, opts)
        print(f"{'ok  ' if good else 'FAIL'}  {zh}：{text if good else text.strip()[-900:]}")
        ok &= good
        if not good:
            break
    return ok


# ───────────────────────── tune ─────────────────────────
TUNABLE = {"LOOKAHEAD": (0, 1), "BARREL_SHIFTER": (0, 1), "TWO_STAGE_SHIFT": (0, 1), "REGS_DUALPORT": (0, 1), "TWO_CYCLE_ALU": (0, 1), "TWO_CYCLE_COMPARE": (0, 1), "CATCH": (0, 1)}
LUT_MAX, CPI_MAX = 1850, 4.05


def tune(where: Path) -> bool:
    import json
    from cores import CORES, Core
    ans = answers(where / "tune.txt")
    params = {}
    for k, allowed in TUNABLE.items():
        v = ans.get(k, "")
        if v not in map(str, allowed):
            print(f"FAIL  {k} 要写 0 或 1，现在是“{v}”")
            return False
        params[k] = int(v)
    base = CORES["pico"]
    CORES["tune"] = Core("练习 tune", base.src, base.adapter, params=params, retire=base.retire, one_port=True, known=base.known)
    good, text = flow.official_tests("tune", flow.build("tune"), [])
    if not good:
        print("FAIL  官方测试没有通过：\n" + text)
        return False
    p = run([flow.build("tune"), "--json", "--lat", "1", flow.program("crc"), flow.program("sort")])
    rows = [json.loads(t) for t in p.stdout.splitlines() if t.startswith("{")]
    cpi = sum(r["region_cycles"] for r in rows) / sum(r["region_insns"] for r in rows)
    from concurrent.futures import ThreadPoolExecutor
    from compare import Store, size
    lut = size(Store(False), ["tune"], ThreadPoolExecutor(1))["rows"]["tune"]["lut"]
    fast, small = cpi <= CPI_MAX, lut <= LUT_MAX
    print(f"{'ok  ' if fast else 'FAIL'}  crc 和 sort 合起来的 CPI：{cpi:.2f}，要求不超过 {CPI_MAX}")
    print(f"{'ok  ' if small else 'FAIL'}  ECP5 的查找表：{lut} 个，要求不超过 {LUT_MAX}")
    return fast and small


# ───────────────────────── hunt ─────────────────────────
# 改坏的是哪一处，编码之后放在这里。想自己找，就先别解码
SECRET = ("aGF6YXJkM19mcm9udGVuZC52CWFzc2lnbiBqdW1wX3RhcmdldF9yZHkgPSAhbWVtX2FkZHJfaG9s"
          "ZDsJYXNzaWduIGp1bXBfdGFyZ2V0X3JkeSA9ICFyZXNldF9ob2xkb2ZmOw==")
SRC = BUILD / "hunt/src"                                            # 改坏的那一份，全部源文件都在，读它


def broken() -> Path:
    """编译改坏的 Hazard3，返回仿真程序"""
    return flow.build("hazard3", patch=tuple(base64.b64decode(SECRET).decode().split("\t")), tag="hunt", mirror=SRC)


HUNT_PROGRAMS = ("list", "sort", "crc")


def show(where: Path) -> bool:
    sim = broken()
    print(f"改坏的 Hazard3，源代码在 {SRC.relative_to(HERE)}/")
    for zh, opts, files in (("官方测试，latency 1", ["--lat", "1"], flow.official()), ("官方测试，latency 3", ["--lat", "3"], flow.official()),
                            ("sort，latency 1", ["--lat", "1"], [flow.program("sort")]), ("sort，latency 3", ["--lat", "3"], [flow.program("sort")])):
        p = run([sim, *opts, *(["--quiet"] if len(files) > 1 else []), *files])
        print(f"── {zh} ──\n{p.stdout.strip()[-2600:]}")
    return True


def hunt(where: Path) -> bool:
    sim, text = broken(), (where / "hunt.txt").read_text(encoding="utf-8")
    ans = {m.group(1): m.group(2).strip() for m in re.finditer(r"^(文件|这一行|改成)[ \t]*=[ \t]*(.*)$", text, re.M)}
    if not all(ans.get(k) for k in ("文件", "这一行", "改成")):
        print(f"FAIL  hunt.txt 还没有填完。改坏的那一份源代码在 {SRC.relative_to(HERE)}/，make hunt 看它出错的样子")
        return False
    if not (SRC / ans["文件"]).is_file():
        print(f"FAIL  {SRC.relative_to(HERE)}/ 里没有 {ans['文件']} 这个文件")
        return False
    code = (SRC / ans["文件"]).read_text(encoding="utf-8")
    lines = [t for t in code.splitlines() if t.strip() == ans["这一行"]]
    if len(lines) != 1:
        print(f"FAIL  {ans['文件']} 里和“这一行”一样的有 {len(lines)} 行，应当正好一行（照抄整行，前面的空格不用抄）")
        return False
    upstream = next(f for f in flow.sources(flow.core("hazard3")) if f.name == ans["文件"]).read_text(encoding="utf-8")
    if lines[0] in upstream.splitlines():
        print("FAIL  这一行没有被改过，和作者写的一样")
        return False
    fixed = code.replace(lines[0], lines[0].replace(ans["这一行"], ans["改成"]))
    sim, ok = flow.build("hazard3", patch=(ans["文件"], upstream, fixed), tag=f"hunt_{where.name}"), True
    for opts, zh in ((["--lat", "1"], "latency 1"), (["--lat", "3"], "latency 3"), (["--lat", "6"], "latency 6"), (["--jitter", "1"], "随机快慢"), (["--jitter", "2"], "随机快慢，另一个种子")):
        p = run([sim, *opts, "--quiet", *flow.official(), *map(flow.program, HUNT_PROGRAMS)])
        good = p.returncode == 0
        print(f"{'ok  ' if good else 'FAIL'}  {zh}：{p.stdout.strip().splitlines()[-1] if good else p.stdout.strip()[-600:]}")
        ok &= good
        if not good:
            break
    return ok


def main() -> int:
    name, where = sys.argv[1], HERE / sys.argv[2]
    ok = {"find": find, "cycles": cycles, "adapter": adapter, "tune": tune, "hunt": hunt, "show": show}[name](where)
    if name == "show":
        return 0
    print(f"{'PASS' if ok else 'FAIL'}  {name}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
