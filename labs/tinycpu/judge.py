"""这一章练习的裁判。平时用 make ex-名字；加 SOL=1 改为检查 sol/ 里的参考答案。

    python3 judge.py mul ex          检查 ex/mul.asm
"""
import re
import subprocess
import sys
from pathlib import Path

from tinyasm import assemble, load_isa
from tinyemu import Unset, decode, run

BUILD = Path("build")


class Fail(Exception):
    """一条要告诉读者的错误"""


# ─────────────────────────────── 几件公用的事 ───────────────────────────────
def load(path, isa):
    """汇编一份程序，返回 16 个字节和指令条数"""
    try:
        prog = assemble(Path(path).read_text(encoding="utf-8"), isa)
    except ValueError as e:
        raise Fail(f"汇编没有通过。{path} {e}") from None
    if not prog:
        raise Fail(f"{path} 里一条指令也没有")
    rom = [int(bits.replace(" ", ""), 2) for bits, _ in prog]
    return rom + [0] * (16 - len(rom)), len(rom)


def simulate(files, top, name, *plus):
    """编译，运行，返回（退出码，输出）"""
    exe = BUILD / f"ex_{name}.vvp"
    c = subprocess.run(["iverilog", "-g2012", "-s", top, "-o", str(exe), *map(str, files)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if c.returncode:
        raise Fail("电路没有通过编译：\n" + "\n".join(t for t in c.stdout.split("\n") if "sorry: constant selects" not in t))
    r = subprocess.run(["vvp", "-n", str(exe), *plus], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return r.returncode, "\n".join(t for t in r.stdout.split("\n") if not re.search(r"VCD info|\$finish|^\s+Time:", t))


def on_cpu(rom, cpu, name, limit=300):
    """让一颗处理器运行 rom，最多 limit 个周期。返回（每条指令之后的记录，送出的数，有没有停机）"""
    hexfile, trace = BUILD / f"ex_{name}.hex", BUILD / f"ex_{name}.trace"
    hexfile.write_text("".join(f"{b:02x}\n" for b in rom))
    simulate([cpu, "tb_run.sv"], "tb_run", name, f"+prog={hexfile}", f"+trace={trace}", f"+max={limit}")
    recs = [t.split() for t in trace.read_text().split("\n") if t]
    return recs, [t[6] for t in recs if t[6] != "-"], bool(recs) and recs[-1][0] == recs[-1][5]


def pairs(byte):
    """8 位写成两位一组：0x6c → 01 10 11 00"""
    return " ".join(f"{byte & 0xff:08b}"[k:k + 2] for k in range(0, 8, 2))


def said(outs):
    return " ".join(outs[:12]) + (f" …（共 {len(outs)} 个）" if len(outs) > 12 else "") if outs else "什么也没有送出"


def check_program(rom, isa, limit=300):
    """先在标准答案上走一遍：程序本身有没有毛病。返回送出的数"""
    outs, halted = [], False
    try:
        for pc, _, nxt, out in run(rom, limit):
            outs += [str(out)] if out is not None else []
            halted = nxt == pc
    except Unset as e:
        raise Fail(f"程序执行到 PC = {e.pc} 的 {decode(rom[e.pc], isa)}，它要读 {e}，可是还没有给 {e} 赋过值") from None
    if not halted:
        raise Fail(f"跑了 {limit} 条还没有停机，送出的数：{said(outs)}。最后要有一条跳到自己的 jne，而且用的寄存器和 r0 不相等")
    return outs


# ─────────────────────────────── 各道练习 ───────────────────────────────
def ex_decode(where):
    isa, bad, total = load_isa(), 0, 0
    for no, raw in enumerate(Path(where, "decode.txt").read_text(encoding="utf-8").split("\n"), 1):
        left, eq, right = (t.strip() for t in raw.split("#")[0].partition("="))
        if not eq:
            continue
        total += 1
        hexleft = left.startswith("0x")
        asm, byte = (right, left) if hexleft else (left, right)
        if right in ("", "?"):
            print(f"  ? {left:<16} 还没有填")
            bad += 1
            continue
        try:
            by_asm = int(assemble(asm, isa)[0][0].replace(" ", ""), 2)
        except (ValueError, IndexError) as e:
            raise Fail(f"第 {no} 行的 {asm} 汇编不了：{str(e).split('：', 1)[-1]}") from None
        try:
            by_hex = int(byte, 16)
        except ValueError:
            raise Fail(f"第 {no} 行：等号右边要写两位十六进制数，不是 {byte}") from None
        good = by_asm == by_hex
        bad += not good
        print(f"  {'✓' if good else '✗'} {left:<16} = {right}")
        if not good and hexleft:
            print(f"      题目的 8 位是 {pairs(by_hex)}，你写的这条翻译出来是 {pairs(by_asm)}")
        elif not good:
            print(f"      你写的 8 位是 {pairs(by_hex)}，那是 {decode(by_hex, isa)}")
    if bad:
        raise Fail(f"{total} 行里有 {bad} 行不对。先写成二进制，按 2 位一组对照 isa.txt")
    return f"{total} 行全部正确"


def ex_mul(where):
    isa = load_isa()
    rom, n = load(f"{where}/mul.asm", isa)
    outs = check_program(rom, isa)
    if outs != ["156"]:
        raise Fail(f"应当只送出一个 156，你的程序送出的是：{said(outs)}")
    recs, outs, halted = on_cpu(rom, "tinycpu.sv", "mul")
    if outs != ["156"] or not halted:
        raise Fail(f"在处理器上送出的是：{said(outs)}")
    k = next(i for i, t in enumerate(recs, 1) if t[6] != "-")
    return f"送出 156。程序 {n} 条，第 {k} 个周期送出结果"


REPLAY = [0x0b, 0x11, 0x20, 0x32, 0x69, 0x82, 0x57, 0xd1, 0xe3] + [0] * 7       # 要重现的那段程序的机器码


def ex_replay(where):
    isa = load_isa()
    rom, _ = load(f"{where}/replay.asm", isa)
    want, _, _ = on_cpu(REPLAY, "tinycpu.sv", "replay0")
    got, _, _ = on_cpu(rom, "tinycpu.sv", "replay", len(want))
    names = ["PC", "r0", "r1", "r2", "r3", "下一个 PC", "送出的数"]
    for n, w in enumerate(want):
        g = got[n] if n < len(got) else ["（已经停了）"] * 7
        diff = [f"{name} 应当是 {a}，你的是 {b}" for name, a, b in zip(names, w, g) if a != b]
        if diff:
            raise Fail(f"前 {n} 个周期一样，第 {n + 1} 个周期之后：{'；'.join(diff)}")
    return f"{len(want)} 个周期，PC、四个寄存器和送出的数都和波形一样"


def ex_sub(where):
    isa = load_isa(f"{where}/sub.txt")
    if "sub" not in isa:
        raise Fail(f"{where}/sub.txt 里还没有 sub 那一行")
    try:
        got = assemble("sub r1, r3", isa)[0][0].replace(" ", "")
    except ValueError as e:
        raise Fail(f"{where}/sub.txt 里 sub 那一行写得不对：{e}") from None
    if got != "10010111":
        raise Fail(f"{where}/sub.txt：sub r1, r3 应当翻译成 10 01 01 11，你的表给出 {got}")
    print("  ✓ 汇编器认识 sub 了：sub r1, r3 → 10 01 01 11")
    rc, out = simulate([f"{where}/sub.sv", "ex/tb_sub.sv"], "tb_sub", "sub")
    if rc:
        raise Fail("随机程序测试没有通过：\n" + out.strip())
    print("  ✓ " + out.strip().removeprefix("PASS  "))
    rom, _ = load("ex/countdown.asm", isa)
    _, outs, halted = on_cpu(rom, f"{where}/sub.sv", "countdown")
    if outs != ["5", "4", "3", "2", "1", "0"] or not halted:
        raise Fail(f"ex/countdown.asm 应当送出 5 4 3 2 1 0，你的处理器送出的是：{said(outs)}")
    return "倒数程序送出 5 4 3 2 1 0"


def ex_hunt(where):
    isa = load_isa()
    rom, _ = load(f"{where}/hunt.asm", isa)
    want = check_program(rom, isa)
    if not want:
        raise Fail("程序一个数也没有送出：处理器装进芯片以后，只有 out 送出来的东西才看得见")
    print(f"  正确的处理器     送出 {said(want)}")
    missed = []
    for k in "abc":
        _, outs, halted = on_cpu(rom, f"hunt/cpu_{k}.sv", f"hunt_{k}")
        caught = outs != want or not halted
        missed += [] if caught else [f"cpu_{k}"]
        note = "" if halted else "，而且停不下来"
        print(f"  {'✓' if caught else '✗'} hunt/cpu_{k}.sv  送出 {said(outs)}{note}{'' if caught else '，和正确的一样'}")
    if missed:
        raise Fail(f"{'、'.join(missed)} 蒙混过关了。再想想：你的程序有没有让每一根线都用上？")
    return "一段程序，三颗坏处理器都露馅了"


def ex_twostep(where):
    rc, out = simulate([f"{where}/twostep.sv", "ex/tb_twostep.sv"], "tb_twostep", "twostep")
    if rc:
        raise Fail("随机程序测试没有通过：\n" + out.strip())
    print("  ✓ " + out.strip().removeprefix("PASS  "))
    js = BUILD / "ex_twostep.stat"
    c = subprocess.run(["yosys", "-q", "-p", f"read_verilog -sv {where}/twostep.sv; hierarchy -top twostep; proc; opt_expr; opt_clean; tee -q -o {js} stat"],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if c.returncode:
        raise Fail("Yosys 读不进来：\n" + c.stdout)
    adders = sum(int(n) for n in re.findall(r"^\s+(\d+)\s+\$(?:add|sub|alu)$", js.read_text(), re.M))
    if adders != 1:
        raise Fail(f"加法器有 {adders} 个，要求只有一个：先用选择器选好两个加数，再加一次")
    return "每条指令两个周期，加法器只有一个"


def main():
    name, where = sys.argv[1], sys.argv[2]
    BUILD.mkdir(exist_ok=True)
    try:
        good = globals()[f"ex_{name}"](where)
    except Fail as e:
        print(f"FAIL  {name}：{e}")
        return 1
    print(f"PASS  {name}：{good}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
