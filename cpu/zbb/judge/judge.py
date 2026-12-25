#!/usr/bin/env python3
"""项目 4 的裁判。每个里程碑一个子命令，由 Makefile 调用（读者用 make grade-名字）：

  judge.py isa    表.py                          汇编器和模拟器用的那张表
  judge.py rtl    --rtl 目录 [--seed N]          硬件：先逐条试译码和运算，再跑旧的回归、官方测试和随机程序
  judge.py prove  --rtl 目录 --spec 文件         先核对规范，再证明硬件和规范一致
  judge.py fast   --rtl 目录 --prog 文件         四个函数：结果要对，还要够快
  judge.py small  --rtl 目录 --alu 文件          换上省面积的 ALU：功能照旧，晶体管不超过限额，处理器最长的路不变长
  judge.py accept [--sol]                       五关一起过，打印验收单

标准答案在 ref.py（语义照手册写）和 tests/（GNU 汇编器的编码、官方测试）里。先做完再看。
随机程序的种子每次都不同，出错时会打印出来，加 SEED=种子 就能重现。
"""
from __future__ import annotations

import argparse
import os
import random
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parents[1]
sys.path.insert(0, str(LAB / "tools"))
import plug  # noqa: E402
import rvsim  # noqa: E402
from env import tool_env  # noqa: E402

M = 0xFFFFFFFF
OP, OP_IMM = 0b0110011, 0b0010011
REF = plug.load(HERE / "ref.py")
CORNERS = [0, 1, 2, 0x7F, 0x80, 0xFF, 0x100, 0x7FFF, 0x8000, 0xFFFF, 0x10000, 0x00FF0000, 0x01000000, 0x7FFFFFFF, 0x80000000, 0x80000001, 0xFFFFFFFE, M,
           0x12345678, 0xAAAAAAAA, 0x00800080]
RV32I = {(0, 0): "add", (0, 32): "sub", (1, 0): "sll", (2, 0): "slt", (3, 0): "sltu", (4, 0): "xor", (5, 0): "srl", (5, 32): "sra", (6, 0): "or", (7, 0): "and"}
IMMS = {0: "addi", 2: "slti", 3: "sltiu", 4: "xori", 6: "ori", 7: "andi"}


def wide(s: str) -> int:
    return sum(2 if ord(c) > 0x2E80 else 1 for c in s)


def pad(s: str, w: int) -> str:
    return s + " " * max(1, w - wide(s))


def stop(msg: str) -> None:
    print(f"FAIL  {msg}")
    sys.exit(1)


def pairs(name: str, extra: int = 60) -> list[tuple[int, int]]:
    """一条指令要试的操作数：边角值两两相配，再加一些随机的（长短不一，免得高位总是有 1）。"""
    rng = random.Random(name)
    one = name in REF and REF[name][0] == "R1"
    seconds = [0] if one else [0, 1, 31, 32, 33, 0x80000000, M, 0x7FFFFFFF, 16, 8]
    out = [(a, b) for a in CORNERS for b in seconds]
    out += [(1 << i, 0 if one else i) for i in range(32)] + [(M >> i, 0 if one else 31 - i) for i in range(32)]
    out += [(rng.getrandbits(32) >> rng.randrange(32), rng.getrandbits(32) >> rng.randrange(32)) for _ in range(extra)]
    return out + ([] if one else [(a, a) for a in CORNERS])


# ================================================================== 里程碑 1：表
def gnu() -> dict[str, list[tuple[int, str]]]:
    """tests/encodings.txt：GNU 汇编器给出的机器码。"""
    out: dict[str, list] = {}
    for line in (LAB / "tests/encodings.txt").read_text(encoding="utf-8").splitlines():
        code, text = line.split(None, 1)
        out.setdefault(text.split()[0], []).append((int(code, 16), text))
    return out


FIELDS = [("opcode（第 6 – 0 位）", 0, 7), ("rd（第 11 – 7 位）", 7, 5), ("funct3（第 14 – 12 位）", 12, 3), ("rs1（第 19 – 15 位）", 15, 5),
          ("rs2 那一格（第 24 – 20 位）", 20, 5), ("funct7（第 31 – 25 位）", 25, 7)]


def check_row(name: str, row: tuple, golden: list) -> str:
    """一行有什么毛病；没有就返回空串。"""
    form, op, f3, f7, field, fn = row
    if form != REF[name][0]:
        return f"写法应当是 {REF[name][0]}（{plug.FORMS[REF[name][0]]}），表里写的是 {form}"
    for code, text in golden:
        regs = text.replace(",", "").split()[1:]
        rd, rs1 = rvsim.REG_INDEX[regs[0]], rvsim.REG_INDEX[regs[1]]
        third = field if form == "R1" else int(regs[2]) if form == "SH" else rvsim.REG_INDEX[regs[2]]
        mine = f7 << 25 | third << 20 | rs1 << 15 | f3 << 12 | rd << 7 | op
        if mine != code:
            diff = [w for w, lo, n in FIELDS if (mine ^ code) >> lo & (1 << n) - 1]
            return f"{text} 编成了 {mine:08x}，GNU 汇编器给的是 {code:08x}：不同的是 {'、'.join(diff)}"
    for a, b in pairs(name):
        b = b & 31 if form == "SH" else b
        want = REF[name][5](a, b) & M
        try:
            got = fn(a, b)
        except Exception as e:                                    # 读者写的函数，出什么错都要说清楚
            return f"a = {a:08x}{'' if form == 'R1' else f'、b = {b:08x}'} 时，你的函数出错：{type(e).__name__}: {e}"
        if not isinstance(got, int):
            return f"a = {a:08x} 时，你的函数返回了 {got!r}，应当返回一个整数"
        if got & M != want:
            return f"a = {a:08x}{'' if form == 'R1' else f'、b = {b:08x}'} 时应当是 {want:08x}，你的函数给出 {got & M:08x}"
    return ""


def isa(a) -> int:
    try:
        table = plug.load(a.table)
    except plug.TableError as e:
        stop(str(e))
    golden, good = gnu(), 0
    extra = [n for n in table if n not in REF]
    for name in REF:
        why = "还没有填" if name not in table else check_row(name, table[name], golden[name])
        good += not why
        print(f"  {name:<8}{'对' if not why else '错  ' + why if name in table else '    ' + why}")
    if extra:
        print(f"  表里还多了 {' '.join(extra)}：不影响，也不检查")
    if good < len(REF):
        stop(f"里程碑 1：18 条里对了 {good} 条")
    r = make("zbbtests-iss", f"ZTABLE={a.table}")
    print("  " + r.last)
    if r.code:
        stop("里程碑 1：表单看都对，官方测试却没有过")
    print("PASS  里程碑 1：18 条的编码和 GNU 汇编器一致，语义和手册一致")
    return 0


# ================================================================== 运行 make
class Result:
    def __init__(self, code: int, out: str, secs: float):
        self.code, self.out, self.secs = code, out, secs
        lines = [t for t in out.rstrip().split("\n") if t.strip() and not t.startswith("make")]
        self.last = lines[-1] if lines else "（没有输出）"


def make(*args: str) -> Result:
    t = time.time()
    p = subprocess.run(["make", "-s", *args], cwd=LAB, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return Result(p.returncode, p.stdout.decode("utf-8", "replace").replace(str(ROOT) + "/", ""), time.time() - t)


def run(*cmd: str) -> Result:
    t = time.time()
    p = subprocess.run(cmd, cwd=LAB, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return Result(p.returncode, p.stdout.decode("utf-8", "replace").replace(str(ROOT) + "/", ""), time.time() - t)


# ================================================================== 里程碑 2：译码和运算，一条一条地试
def fields(name: str) -> tuple[int, int, int, int]:
    """名字 → (opcode, funct3, funct7, rs2 那一格；-1 表示随操作数变)。"""
    if name in REF:
        _, op, f3, f7, field, _ = REF[name]
        return op, f3, f7, -1 if field is None else field
    for (f3, f7), n in RV32I.items():
        if n == name:
            return OP, f3, f7, -1
        if n + "i" == name and n in ("sll", "srl", "sra"):
            return OP_IMM, f3, f7, -1
    return OP_IMM, next(k for k, v in IMMS.items() if v == name), -1, -1


def meaning(insn: int) -> str:
    """OP 和 OP-IMM 两大类里的一条机器码 → 指令名；不该认得的返回空串。"""
    op, f3, f7, f2 = insn & 127, insn >> 12 & 7, insn >> 25, insn >> 20 & 31
    if op == OP and (f3, f7) in RV32I:
        return RV32I[f3, f7]
    if op == OP_IMM and f3 in IMMS:
        return IMMS[f3]
    if op == OP_IMM and (f3, f7) in ((1, 0), (5, 0), (5, 32)):
        return RV32I[f3, f7] + "i"
    for name, (form, o, a, b, field, _) in REF.items():
        if (o, a, b) == (op, f3, f7) and (form != "R1" or field == f2):
            return name
    return ""


def expect(name: str, insn: int, a: int, b: int) -> int:
    imm = insn >> 20
    if name in REF:
        form, fn = REF[name][0], REF[name][5]
        return fn(a, 0 if form == "R1" else imm & 31 if form == "SH" else b) & M
    if name in rvsim.ALU_IMM:
        return rvsim.ALU[rvsim.ALU_IMM[name]](a, (rvsim.sx(imm, 12) if name in IMMS.values() else imm & 31) & M) & M
    return rvsim.ALU[name](a, b) & M


def sweep() -> list[tuple[int, int, int]]:
    """要喂给译码器和 ALU 的 (指令, rs1 的值, rs2 的值)。"""
    rng = random.Random(29)
    out = []
    # 一、两大类里的 65 536 种编码，一种不漏（rd、rs1 只占位置，随便取）
    for op in (OP, OP_IMM):
        for hi in range(1 << 12):
            for f3 in range(8):
                out.append((hi << 20 | rng.randrange(32) << 15 | f3 << 12 | rng.randrange(32) << 7 | op, rng.getrandbits(32), rng.getrandbits(32)))
    # 二、每条指令配上边角值和随机值
    for name in [*RV32I.values(), "slli", "srli", "srai", *IMMS.values(), *REF]:
        op, f3, f7, f2 = fields(name)
        for a, b in pairs(name):
            hi = (b & 0xFFF) if f7 < 0 else f7 << 5 | (f2 if f2 >= 0 else b & 31 if op == OP_IMM else 12)
            out.append((hi << 20 | 11 << 15 | f3 << 12 | 10 << 7 | op, a, b))
    return out


NEEDS2 = {"R": "1", "R1": "0", "SH": "0"}


def compare(vecs: list, answers: list[str]) -> tuple[dict[str, str], list[str]]:
    """→ ({指令名: 第一处毛病}, [放行了的非法编码])。毛病按“先报译码、再报结果”的次序，每条指令只报一处。"""
    bad: dict[str, str] = {}
    passed = []
    for (insn, a, b), line in zip(vecs, answers):
        ill, writes, u1, u2, y = line.split()
        name = meaning(insn)
        if not name:
            if ill != "1":
                passed.append(f"{insn:08x}")
            continue
        if name in bad:
            continue
        two = name in RV32I.values() or name in REF and REF[name][0] == "R"
        want = expect(name, insn, a, b)
        src = f"rs1 = {a:08x}" + (f"、rs2 = {b:08x}" if two else f"、移位量 {insn >> 20 & 31}" if name in ("slli", "srli", "srai", "rori") else "")
        if ill != "0":
            bad[name] = f"译码器说 {insn:08x} 是非法指令" if ill == "1" else "illegal 是 x"
        elif writes != "1":
            bad[name] = "控制信号不对：应当只写 rd，数据来自 ALU（看 reg_we、wb_sel、mem_re……）"
        elif u1 != "1":
            bad[name] = "uses_rs1 应当是 1"
        elif u2 != ("1" if two else "0"):
            bad[name] = "uses_rs2 应当是 1：不声明的话，前一条是取数时不会 stall 等它" if two else "uses_rs2 应当是 0：那 5 位是编码，当成寄存器会白白 stall"
        elif y != f"{want:08x}":
            bad[name] = f"{src} 时应当是 {want:08x}，得到 {y}"
    return bad, passed


def exec_answers(sources: list[str], build: Path, vecs: list) -> list[str]:
    return answers([*sources, "judge/exec_path.sv", "judge/tb_exec.sv"], "tb_exec", build, vecs)


def answers(sources: list[str], top: str, build: Path, vecs: list) -> list[str]:
    """编译，把 vecs 一行一行喂进去，拿回每一行的回答。"""
    build.mkdir(parents=True, exist_ok=True)
    vvp = build / f"{top}.vvp"
    r = run("iverilog", "-g2012", "-Wall", "-Wno-timescale", "-s", top, "-o", str(vvp), *sources)
    noise = [t for t in r.out.split("\n") if t.strip() and "sorry: constant selects" not in t]
    if r.code:
        print("\n".join(noise[:12]))
        stop("编译不过，先看上面的报错")
    (build / f"{top}.in").write_text("".join(f"{i:08x} {a:08x} {b:08x}\n" for i, a, b in vecs), encoding="utf-8")
    r = run("vvp", "-n", str(vvp), f"+in={build / f'{top}.in'}", f"+out={build / f'{top}.out'}")
    out = (build / f"{top}.out").read_text(encoding="utf-8").splitlines() if (build / f"{top}.out").exists() else []
    if r.code or len(out) != len(vecs):
        print(r.out[-600:])
        stop("仿真没有跑完")
    return out


def by_instruction(sources: list[str], build: Path, title: str) -> None:
    """逐条试一遍并打印成绩单；有错就到此为止。"""
    vecs = sweep()
    bad, passed = compare(vecs, exec_answers(sources, build, vecs))
    todo = [n for n in REF if n in bad and "非法指令" in bad[n]]
    if len(todo) == len(REF):
        stop(f"{title}：18 条都还是非法指令。先从 andn 开始：译码器放行它，再看 ALU")
    for n in REF:
        if n not in todo:
            print(f"  {n:<8}{'错  ' + bad[n] if n in bad else '对'}")
    if todo:
        print(f"  译码器还不认得：{' '.join(todo)}")
    old = [n for n in bad if n not in REF]
    for n in old[:3]:
        print(f"  原有的 {n} 坏了：{bad[n]}")
    if passed:
        print(f"  有 {len(passed)} 种本该非法的编码被放行，例如 {passed[0]}（funct7 = {int(passed[0], 16) >> 25:07b}，"
              f"rs2 那一格 = {int(passed[0], 16) >> 20 & 31}，funct3 = {int(passed[0], 16) >> 12 & 7:03b}）")
    if bad or passed:
        stop(f"{title}：18 条里对了 {sum(n not in bad for n in REF)} 条" + (f"，原有的坏了 {len(old)} 条" if old else "") + (f"，放行了 {len(passed)} 种非法编码" if passed else ""))
    print(f"  译码：OP 和 OP-IMM 两类的 65536 种编码全部试过，该认的认、不该认的不认；运算：{len(vecs) - 65536} 组操作数全部正确")


def regression(title: str, args: list[str], seed: int, n: int) -> None:
    """放进处理器：旧的测试一个不少，新的加上来。任何一项不过就停。"""
    steps = [("静态检查", ["lint"]),
             ("旧的：rv32ui", ["rvtests"]),
             ("旧的：rv32mi 和中断", ["rvtests", "MAP=platform", "TESTS=--suite rv32mi,course --skip irq_plic"]),
             ("新的：官方 Zbb", ["zbbtests"]),
             ("新的：随机程序", ["zrandom", f"N={n}", f"SEED={seed}", "GENFLAGS=--inject 37"])]
    for what, target in steps:
        r = make(*target, *args)
        warn = target == ["lint"] and "%Warning" in r.out
        if r.code or warn:
            print("\n".join(r.out.rstrip().split("\n")[-14:]))
            stop(f"{title}：{what}" + (f"（重现：make zrandom N={n} SEED={seed} GENFLAGS=\"--inject 37\"）" if "zrandom" in target else ""))
        print(f"  {pad(what, 24)}" + ("没有警告" if target == ["lint"] else re.sub(r"^PASS\s+|指令测试（RTL）：|随机程序：|，逐条与 rvsim 一致", "", r.last)))


def sources_of(rtl: str, alu: str = "", dec: str = "") -> list[str]:
    return [f"{rtl}/alu_pkg.sv", f"{rtl}/rv_pkg.sv", alu or f"{rtl}/alu.sv", dec or f"{rtl}/decoder.sv"]


def rtl(a) -> int:
    build = LAB / a.build
    by_instruction(sources_of(a.rtl), build, "里程碑 2")
    regression("里程碑 2", [f"RTLDIR={a.rtl}", f"B={a.build}"], a.seed, a.n)
    now, was = area(sources_of(a.rtl)), area(BASE)
    print(f"  面积（ALU 和译码器）      {now} 个晶体管，原来是 {was}：多了 {100 * (now - was) / was:.0f}%。这一关不限，里程碑 5 再来省")
    print("PASS  里程碑 2：处理器认得 18 条新指令，原有的功能一样不少")
    return 0


# ================================================================== 里程碑 3：规范和证明
def check_spec(spec: str, build: Path) -> None:
    """规范自己也会写错：先拿它和标准答案比一遍。"""
    vecs = sweep()
    bad: dict[str, str] = {}
    extra = []
    for (insn, a, b), line in zip(vecs, answers([spec, "judge/tb_spec.sv"], "tb_spec", build, vecs)):
        name = meaning(insn)
        hit, u2, value = line.split()
        if name not in REF:
            if hit != "0":
                extra.append(f"{insn:08x}" + (f"（{name}，是 RV32I 的）" if name else "（非法）"))
            continue
        two = REF[name][0] == "R"
        want = expect(name, insn, a, b)
        if name in bad:
            continue
        if hit != "1":
            bad[name] = "没有这一行"
        elif u2 != ("1" if two else "0"):
            bad[name] = f"uses_rs2 应当是 {int(two)}"
        elif value != f"{want:08x}":
            bad[name] = f"a = {a:08x}" + (f"、b = {b:08x}" if two else f"、移位量 {insn >> 20 & 31}" if name == "rori" else "") + f" 时应当是 {want:08x}，规范说 {value}"
    if bad or extra:
        none = [n for n in REF if bad.get(n) == "没有这一行"]
        for n in REF:
            if n not in none:
                print(f"  {n:<8}{'错  ' + bad[n] if n in bad else '对'}")
        if none:
            print(f"  规范里还没有：{' '.join(none)}")
        if extra:
            print(f"  多认了 {len(extra)} 种编码，例如 {extra[0]}")
        stop(f"里程碑 3：规范里 18 条对了 {sum(n not in bad for n in REF)} 条" + (f"，多认了 {len(extra)} 种编码" if extra else ""))
    print("  规范                  18 条都对，65536 种编码里不多认也不少认")


def sby(name: str, top: str, files: list[str], build: Path) -> tuple[bool, Path, float]:
    """证明一段组合逻辑：没有时钟，看一步就够了。"""
    cfg = build / f"{name}.sby"
    cfg.write_text(f"[options]\nmode bmc\ndepth 1\n\n[engines]\nsmtbmc bitwuzla\n\n[script]\nread_verilog -formal -sv {' '.join(Path(f).name for f in files)}\n"
                   f"prep -top {top}\n\n[files]\n" + "\n".join(files) + "\n", encoding="utf-8")
    r = run("sby", "-f", "-d", str(build / name), str(cfg))
    if r.code and "Assert failed" not in r.out:
        print("\n".join(r.out.rstrip().split("\n")[-14:]))
        stop("证明没有得出结论，先看上面的输出")
    return not r.code, build / name, r.secs


def show_counterexample(folder: Path, sources: list[str], spec: str, build: Path) -> None:
    """求解器找到的反例 → 看得懂的一段话。"""
    text = (folder / "engine_0/trace_tb.v").read_text(encoding="utf-8")
    insn, a, b = (int(re.search(rf"PI_{s} <?= 32'b([01]+);", text).group(1), 2) for s in ("insn", "a", "b"))
    ill, writes, u1, u2, y = exec_answers(sources, build, [(insn, a, b)])[0].split()
    hit, s2, value = answers([spec, "judge/tb_spec.sv"], "tb_spec", build, [(insn, a, b)])[0].split()
    name = meaning(insn)
    print(f"  反例                  insn = {insn:08x}（{name or 'funct7 = ' + f'{insn >> 25:07b}' + f'、rs2 那一格 = {insn >> 20 & 31}'}）\n                        rs1 = {a:08x}，rs2 = {b:08x}")
    legal = hit == "1" or name in RV32I.values() or name[:-1] in RV32I.values() or name in IMMS.values()
    want = value if hit == "1" else f"{expect(name, insn, a, b):08x}" if name else ""
    print(f"      规范说            {'合法，结果 ' + want + ('，读 rs2' if (s2 == '1' if hit == '1' else name in RV32I.values()) else '，不读 rs2') if legal else '不是合法的指令'}")
    print(f"      你的电路          {'非法指令' if ill == '1' else '合法，结果 ' + y + ('，读 rs2' if u2 == '1' else '，不读 rs2') + ('' if writes == '1' else '，但没有写 rd')}")


def prove(a) -> int:
    build = LAB / a.build
    build.mkdir(parents=True, exist_ok=True)
    check_spec(a.spec, build)
    # RV32I 的规范原样拿来，只改模块名，好让扩充以后的规范仍然叫 rv_spec
    base = (ROOT / "cpu/tb/rv_spec.sv").read_text(encoding="utf-8")
    if base.count("module rv_spec (") != 1:
        stop("cpu/tb/rv_spec.sv 的样子变了，裁判不认得")
    (build / "rv32i_spec.sv").write_text(base.replace("module rv_spec (", "module rv32i_spec ("), encoding="utf-8")
    src = sources_of(a.rtl, a.alu, a.dec)
    specs = [f"{a.build}/rv32i_spec.sv", a.spec]
    ok, folder, secs = sby("exec", "fv_exec", [*src, *specs, "judge/fv/rv_spec.sv", "judge/exec_path.sv", "judge/fv/fv_exec.sv"], build)
    if not ok:
        show_counterexample(folder, src, a.spec, build)
        stop("里程碑 3：译码器和 ALU 与规范不一致")
    print(f"  译码器 + ALU          对任意指令、任意两个操作数都和规范一致（{secs:.0f} s）")
    if a.quick:
        return 0
    # 整个处理器：环境还是 cpu/tb/fv_core.sv，换上扩充以后的规范
    sys.path.insert(0, str(ROOT / "cpu/tb"))
    import fv
    fv.HERE = HERE / "fv"
    os.chdir(LAB)
    pkg, rv, alu, dec = src
    files = [pkg, rv, alu, "../common/regfile.sv", dec, "../common/lsu.sv", "../trap/csr.sv", "../trap/core_trap.sv", *specs]
    name = f"fv_core_trap_zbb_{Path(a.build).name}"
    if fv.main(["--files", " ".join(files), "--defs", "-DCORE=core_trap -DTRAPS", "--name", name, "--env", str(ROOT / "cpu/tb/fv_core.sv"),
                "--depth", str(a.depth), "--engine", "smtbmc bitwuzla"]):
        stop("里程碑 3：放进流水线以后和规范不一致")
    print("PASS  里程碑 3：规范写对了，处理器和它一致")
    return 0


# ================================================================== 里程碑 4：四个函数
FUNCS = {"length": "字符串的长度", "clamp": "限制范围", "swap": "倒转字节序", "count": "数 1 的个数"}
LIMIT = {"length": 2.4, "clamp": 1.25, "swap": 1.8, "count": 2.4}               # 至少要快几倍（参考答案在 40 份数据上最少快 2.67、1.33、1.98、2.70 倍）
SAVED = [2, 3, 4, 8, 9, *range(18, 28)]                                         # sp gp tp s0 – s11：函数不许改


class Bench:
    """一份测试数据和调用它们的主程序。同一份数据给原来的写法和你的写法各跑一遍。"""

    def __init__(self, seed: int):
        rng = random.Random(seed)
        self.code, self.data, self.checks = [], [], []
        texts = [bytes(rng.randrange(1, 256) for _ in range(n)) for n in (0, 1, 3, 4, 7, rng.randrange(20, 40), rng.randrange(60, 100), rng.randrange(150, 200))]
        for i, t in enumerate(texts):
            tail = bytes(rng.choice((0, 255, rng.randrange(256))) for _ in range(-(len(t) + 1) % 4 + 4))       # 结尾的 0 后面是任意的内容
            self.data.append((f"s{i}", t + b"\0" + tail))
            self.call("length", [f"la a0, s{i}"], ("ret", len(t)))
        for i, n in enumerate((1, rng.randrange(5, 9), rng.randrange(40, 64))):
            lo, hi = sorted((rng.randrange(-300, 100), rng.randrange(100, 300)))
            xs = [rng.choice((rng.randrange(-400, 400), rng.getrandbits(32) - (1 << 31))) for _ in range(n)]
            self.array("clamp", f"c{i}", xs, [min(max(x, lo), hi) for x in xs], [f"li a2, {lo}", f"li a3, {hi}"])
        for i, n in enumerate((1, rng.randrange(5, 9), rng.randrange(40, 64))):
            xs = [rng.getrandbits(32) for _ in range(n)]
            self.array("swap", f"w{i}", xs, [int.from_bytes(x.to_bytes(4, "little"), "big") for x in xs], [])
        for i, n in enumerate((1, rng.randrange(5, 9), rng.randrange(40, 64))):
            xs = [rng.choice((0, M, rng.getrandbits(32))) for _ in range(n)]
            self.data.append((f"b{i}", b"".join(x.to_bytes(4, "little") for x in xs)))
            self.call("count", [f"la a0, b{i}", f"li a1, {n}"], ("ret", sum(bin(x).count("1") for x in xs)))

    def array(self, fn: str, name: str, xs: list[int], want: list[int], more: list[str]) -> None:
        self.data.append((name, b"".join((x & M).to_bytes(4, "little") for x in xs)))
        self.call(fn, [f"la a0, {name}", f"li a1, {len(xs)}", *more], ("mem", name, [w & M for w in want]))

    def call(self, fn: str, args: list[str], check: tuple) -> None:
        self.code += [*args, "csrr s2, mcycle", f"call{len(self.checks)}: jal ra, {fn}", "csrr s3, mcycle", "sub s3, s3, s2"]
        self.checks.append((fn, check))

    def source(self, functions: str) -> str:
        lines = ["        j main_of_judge", functions, "main_of_judge:", "        li sp, 0x10000", "        li gp, 0x600D", "        li tp, 0x7EAD"]
        lines += [f"        li s{k}, 0x{0x5A000 + k:x}" for k in range(12)] + ["        " + t if ":" not in t else t for t in self.code] + ["        ebreak", "        .data"]
        for name, raw in self.data:
            lines += ["        .align 2", f"{name}:"] + [f"        .byte {', '.join(map(str, raw[k:k + 16]))}" for k in range(0, len(raw), 16)]
        return "\n".join(lines) + "\n"


def run_functions(path: Path, label: str, bench: Bench, build: Path, vvp: Path) -> tuple[dict[str, int], str]:
    """在处理器上跑一遍 → ({函数: 周期数}, 第一处错误)。"""
    import rvasm
    import rvcheck
    text = path.read_text(encoding="utf-8")
    try:
        alone = rvasm.assemble(text, 0, str(path.relative_to(LAB)))             # 先单独汇编一次，报错时行号才对得上
        missing = [f for f in FUNCS if f not in alone.symbols]
        if missing:
            stop(f"里程碑 4：{path.relative_to(LAB)} 里没有标号 {'、'.join(missing)}")
        img = rvasm.assemble(bench.source(text), 0, "主程序")
    except rvasm.AsmError as e:
        stop(f"里程碑 4：{e}")
    words = [int.from_bytes(img.data[k:k + 4], "little") for k in range(0, len(img.data), 4)]
    hexf, trace = build / f"{label}.hex", build / f"{label}.trace"
    hexf.write_text("".join(f"{w:08x}\n" for w in words), encoding="utf-8")
    r = run("vvp", "-n", str(vvp), f"+hex={hexf}", f"+trace={trace}", f"+regs={build / f'{label}.regs'}", "+max=200000")
    lines = [t for t in trace.read_text(encoding="utf-8").split("\n") if t.strip()]

    # 模拟器跟着走一遍：逐条核对处理器，顺便看每次调用前后的寄存器、返回值和时间
    sim = rvsim.Sim("small", "rv32i_zicsr_zicntr")
    sim.load_words(words)
    calls = {img.symbols[f"call{k}"]: k for k in range(len(bench.checks))}
    cycles, now, before, start, wrong = {f: 0 for f in FUNCS}, None, [], 0, ""
    for i, line in enumerate(lines):
        pc = int(line.split()[0], 16)
        if now is not None and pc == start + 4:                                 # 回来了
            fn, check = bench.checks[now]
            changed = [rvsim.ABI[n] for n in SAVED if sim.x[n] != before[n]]
            if changed:
                return cycles, f"{fn} 改动了 {'、'.join(changed)}，没有恢复"
            if check[0] == "ret" and sim.x[10] != check[1]:
                return cycles, f"{fn} 应当返回 {check[1]}，得到 {rvsim.s32(sim.x[10])}"
            if check[0] == "mem":
                at = img.symbols[check[1]]
                got = [int.from_bytes(sim.ram[at + 4 * k:at + 4 * k + 4], "little") for k in range(len(check[2]))]
                k = next((k for k, (g, w) in enumerate(zip(got, check[2])) if g != w), -1)
                if k >= 0:
                    was = int.from_bytes(img.data[at + 4 * k:at + 4 * k + 4], "little")
                    return cycles, f"{fn} 的第 {k} 个数原来是 {was:08x}，应当变成 {check[2][k]:08x}，得到 {got[k]:08x}"
            now = None
        if pc in calls and now is None:
            now, before, start = calls[pc], list(sim.x), pc
        try:
            want = rvcheck.follow(sim, line, i)
        except rvsim.SimError as e:
            return cycles, str(e)
        if not rvcheck.same(line, want):
            return cycles, f"处理器和模拟器在第 {i + 1} 条指令上不一致：\n      模拟器  {rvcheck.describe(want)}\n      处理器  {rvcheck.describe(line)}"
        if pc - 8 in calls:                                                     # 刚执行完 sub s3, s3, s2：s3 是这次调用的周期数
            cycles[bench.checks[calls[pc - 8]][0]] += sim.x[19]
    if not sim.halted:
        return cycles, f"程序没有走到结尾（{lines and rvcheck.describe(lines[-1])}）：{r.last}"
    return cycles, wrong


def fast(a) -> int:
    build = LAB / a.build
    build.mkdir(parents=True, exist_ok=True)
    os.chdir(LAB)
    plug.install(REF)
    r = make(f"{a.build}/tb_core_trap.vvp", f"RTLDIR={a.rtl}", f"B={a.build}")
    if r.code:
        print(r.out[-800:])
        stop("里程碑 4：处理器编译不过")
    bench, vvp = Bench(a.seed), build / "tb_core_trap.vvp"
    old, wrong = run_functions(HERE / "base.s", "base", bench, build, vvp)
    if wrong:
        stop(f"里程碑 4：连原来的写法也没有跑对，先过里程碑 2。{wrong}")
    new, wrong = run_functions((LAB / a.prog).resolve(), "fast", bench, build, vvp)
    if wrong:
        stop(f"里程碑 4：{wrong}\n      （重现：make ex-fast SEED={a.seed}）")
    slow = []
    print(f"  {pad('函数', 10)}{pad('', 16)}{'原来':>6}{'现在':>8}{'快了':>8}{'要求':>8}")
    for f, what in FUNCS.items():
        x = old[f] / max(new[f], 1)
        slow += [f] if x < LIMIT[f] else []
        print(f"  {pad(f, 10)}{pad(what, 16)}{old[f]:8d}{new[f]:10d}{x:8.2f} 倍{LIMIT[f]:7.2f} 倍{'   还不够' if x < LIMIT[f] else ''}")
    if slow:
        stop(f"里程碑 4：结果都对，{'、'.join(slow)} 还不够快")
    print("PASS  里程碑 4：四个函数结果都对，也都够快")
    return 0


# ================================================================== 面积
BASE = ["../common/alu_pkg.sv", "../common/rv_pkg.sv", "../common/alu.sv", "../common/decoder.sv"]


def area(sources: list[str]) -> int:
    """ALU 和译码器各自综合成 CMOS 门以后的晶体管数之和，数法和 make area 相同。"""
    sys.path.insert(0, str(ROOT / "cpu/tb"))
    import area as counter
    os.chdir(LAB)
    pkg, rv, alu, dec = sources
    return counter.measure("alu", f"{pkg} {alu}")[0]["transistors"] + counter.measure("decoder", f"{pkg} {rv} {dec}")[0]["transistors"]


def longest(build: str, *args: str) -> tuple[int, str]:
    """整个处理器最长的组合路径有几级门，途经哪里（make depth）。"""
    r = make("depth", f"B={build}", *args)
    m = re.search(r"最长的组合路径：(\d+) 级门", r.out)
    if r.code or not m:
        print(r.out[-600:])
        stop("数不出最长的路径，先看上面的输出")
    way = re.search(r"途经\s+(.+)", r.out)
    return int(m.group(1)), way.group(1).strip() if way else ""


AREA_LIMIT = 45                                                                 # 里程碑 5：ALU 和译码器最多比原来多百分之几


def small(a) -> int:
    build = LAB / a.build
    src = sources_of(a.rtl, a.alu)
    vecs = sweep()
    bad, passed = compare(vecs, exec_answers(sources_of(a.rtl), build, vecs))
    if bad or passed:
        stop(f"里程碑 5：先过里程碑 2。{a.rtl}/ 里的处理器还没有全对，省面积要从一份对的开始")
    names = set(re.findall(r"alu_pkg::(\w+)", (LAB / a.alu).read_text(encoding="utf-8")))
    if names <= set(re.findall(r"alu_pkg::(\w+)", (LAB / BASE[2]).read_text(encoding="utf-8"))):
        stop(f"里程碑 5：{a.alu} 还是原来的 10 种运算。先把 {a.rtl}/alu.sv 整个复制过来，再动手合并")
    by_instruction(src, build, "里程碑 5")
    r = run("verilator", "--lint-only", "-Wall", "-Wno-DECLFILENAME", "--quiet", "--top-module", "exec_path", *src, "judge/exec_path.sv")
    if r.code or "%Warning" in r.out:
        print("\n".join(r.out.rstrip().split("\n")[-12:]))
        stop("里程碑 5：静态检查有警告")
    # 省面积最容易在没试到的角落里出错，所以这一关直接用证明
    (build / "rv32i_spec.sv").write_text((ROOT / "cpu/tb/rv_spec.sv").read_text(encoding="utf-8").replace("module rv_spec (", "module rv32i_spec ("), encoding="utf-8")
    spec = "sol/prove/zbb_spec.sv"
    ok, folder, secs = sby("exec_small", "fv_exec", [*src, f"{a.build}/rv32i_spec.sv", spec, "judge/fv/rv_spec.sv", "judge/exec_path.sv", "judge/fv/fv_exec.sv"], build)
    if not ok:
        show_counterexample(folder, src, spec, build)
        stop("里程碑 5：和规范不一致")
    print(f"  证明：对任意指令、任意两个操作数都和规范一致（{secs:.0f} s）")
    now, was, first = area(src), area(BASE), area(sources_of(a.rtl))
    more = 100 * (now - was) / was
    print(f"  ALU 和译码器：原来 {was} 个晶体管，里程碑 2 的写法 {first}，现在 {now}：多了 {more:.1f}%，限额 {AREA_LIMIT}%")
    if more > AREA_LIMIT:
        stop(f"里程碑 5：还要再省 {now - was * (100 + AREA_LIMIT) // 100} 个晶体管")
    (deep, way), (old, _) = longest(f"{a.build}/depth", f"RTLDIR={a.rtl}", f"DUT={a.alu}"), longest(f"{a.build}/depth0", "RTLDIR=../common")
    print(f"  处理器最长的路：原来 {old} 级门，现在 {deep} 级" + (f"，途经 {way}" if deep > old else ""))
    if deep > old:
        stop(f"里程碑 5：最长的路比原来长了 {deep - old} 级，时钟要变慢")
    print("PASS  里程碑 5：功能一样，面积在限额之内，最长的路没有变长")
    return 0


STEPS = [("isa", "汇编器和模拟器认得 18 条"), ("rtl", "处理器认得，旧的不少"), ("prove", "规范与证明"), ("fast", "四个函数够快"), ("small", "面积在限额内")]


def accept(a) -> int:
    good = 0
    for k, (name, what) in enumerate(STEPS, 1):
        r = make(f"ex-{name}", *(["SOL=1"] if a.sol else []))
        ok = not r.code and r.last.startswith("PASS")
        good += ok
        why = [t for t in r.out.split("\n") if t.startswith("FAIL")]
        said = re.sub(r"^FAIL +(里程碑 .：)?", "", (why or [r.last])[-1]).split("。")[0]
        print(f"  里程碑 {k}  {pad(what, 25)}{'通过' if ok else '没过'}{r.secs:4.0f} s" + ("" if ok else f"  {said}"), flush=True)
    print(f"{'PASS' if good == len(STEPS) else 'FAIL'}  验收：{good} / {len(STEPS)}")
    return 0 if good == len(STEPS) else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("isa")
    p.add_argument("table")
    p = sub.add_parser("rtl")
    p.add_argument("--rtl", required=True)
    p.add_argument("--build", default="build/judge")
    p.add_argument("--seed", type=int, default=random.SystemRandom().randrange(1000, 10 ** 6))
    p.add_argument("-n", type=int, default=20)
    p = sub.add_parser("prove")
    p.add_argument("--rtl", required=True)
    p.add_argument("--spec", required=True)
    p.add_argument("--alu", default="")
    p.add_argument("--dec", default="")
    p.add_argument("--build", default="build/judge")
    p.add_argument("--depth", type=int, default=8)
    p.add_argument("--quick", action="store_true", help="只证明译码器和 ALU")
    p = sub.add_parser("fast")
    p.add_argument("--rtl", required=True)
    p.add_argument("--prog", required=True)
    p.add_argument("--build", default="build/judge")
    p.add_argument("--seed", type=int, default=random.SystemRandom().randrange(1000, 10 ** 6))
    p = sub.add_parser("small")
    p.add_argument("--rtl", required=True)
    p.add_argument("--alu", required=True)
    p.add_argument("--build", default="build/judge")
    p = sub.add_parser("accept")
    p.add_argument("--sol", action="store_true")
    p = sub.add_parser("area")
    p.add_argument("--rtl", required=True)
    p.add_argument("--alu", default="")
    a = ap.parse_args()
    if a.cmd == "area":
        now, was = area(sources_of(a.rtl, a.alu)), area(BASE)
        print(f"ALU 和译码器：{now} 个晶体管，原来是 {was}，多了 {now - was}（{100 * (now - was) / was:.1f}%）")
        return 0
    return {"isa": isa, "rtl": rtl, "prove": prove, "fast": fast, "small": small, "accept": accept}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
