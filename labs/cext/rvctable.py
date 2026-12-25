#!/usr/bin/env python3
"""16 位的编码一共只有 65536 种，全部列出来核对。

    python3 rvctable.py judge build/rvc.out    展开器的输出和标准答案比，按指令统计（tb_rvc.sv 写的，第 n 行是编码 n 的结果）
    python3 rvctable.py gnu                    标准答案自己靠得住吗：把 49152 种编码交给 GNU 的反汇编器，一种一种比
    python3 rvctable.py show 0505 4501 …       看几种编码各是什么
    judge 和 gnu 后面加 --zcb                  再算上 Zcb 扩展在 RV32IMC 上的八条

标准答案来自 tools/rv_rvc.py 里照手册抄的那张表。最低两位是 11 的是 32 位指令，不归展开器管。
"""
from __future__ import annotations

import re
import subprocess
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import rv_rvc  # noqa: E402
import rvasm  # noqa: E402
import rvsim  # noqa: E402
from env import riscv_prefix, tool_env  # noqa: E402

CODES = [c for c in range(65536) if c & 3 != 3]
ZCB = [rv_rvc.Row(line) for line in """
c.lbu    ; 100 000 rs1' uimm[0|1] rd' 00     ; rd, imm(rs1)  ; lbu rd rs1 0
c.lhu    ; 100 001 rs1' 0 uimm[1] rd' 00     ; rd, imm(rs1)  ; lhu rd rs1 0
c.lh     ; 100 001 rs1' 1 uimm[1] rd' 00     ; rd, imm(rs1)  ; lh rd rs1 0
c.sb     ; 100 010 rs1' uimm[0|1] rs2' 00    ; rs2, imm(rs1) ; sb 0 rs1 rs2
c.sh     ; 100 011 rs1' 0 uimm[1] rs2' 00    ; rs2, imm(rs1) ; sh 0 rs1 rs2
c.zext.b ; 100 111 rd'/rs1' 11 000 01        ; rd            ; andi rd rd 0
c.not    ; 100 111 rd'/rs1' 11 101 01        ; rd            ; xori rd rd 0
c.mul    ; 100 111 rd'/rs1' 10 rs2' 01       ; rd, rs2       ; mul rd rd rs2
""".strip().split("\n")]
WITH_ZCB = "--zcb" in sys.argv


def expand(c: int) -> rv_rvc.Rvc | None:
    r = rv_rvc.expand(c)
    if r is None and WITH_ZCB:
        for row in ZCB:
            if c & row.mask == row.match:
                r = row.decode(c)
                fixed = {"c.zext.b": 255, "c.not": -1}.get(r.name)          # 这两条的立即数是写死的
                return r if fixed is None else replace(r, imm=fixed)
    return r


def word(r: rv_rvc.Rvc) -> int:
    """和它等价的那条 32 位指令的机器码"""
    kind, match = rvsim.INSNS[r.like]
    op, f3 = match & 0x7F, match >> 12 & 7
    if kind == "R":
        return match | r.rs2 << 20 | r.rs1 << 15 | r.rd << 7
    if kind == "S":
        return rvasm.enc_s(op, f3, r.rs1, r.rs2, r.imm)
    if kind == "B":
        return rvasm.enc_b(op, f3, r.rs1, r.rs2, r.imm)
    if kind == "U":
        return r.imm & 0xFFFF_F000 | r.rd << 7 | op
    if kind == "J":
        return rvasm.enc_j(op, r.rd, r.imm)
    if kind == "SYS":
        return match
    return match | (r.imm & 0xFFF) << 20 | r.rs1 << 15 | r.rd << 7          # I、L、移位


def judge(path: str) -> int:
    lines = Path(path).read_text().split("\n")
    right, total, wrong = Counter(), Counter(), []
    for c in CODES:
        r = expand(c)
        name = r.name if r else "不合法的"
        bad, insn = lines[c].split()
        ok = bad == "1" if r is None else bad == "0" and insn == f"{word(r):08x}"
        total[name] += 1
        right[name] += ok
        if not ok:
            wrong.append((c, r, bad, insn))
    names = [row.name for row in rv_rvc.ROWS + (ZCB if WITH_ZCB else [])] + ["不合法的"]
    done = [n for n in names if right[n] == total[n]]
    print(f"{len(done)} / {len(names)} 组全对：" + " ".join(done))
    for n in names:
        if right[n] != total[n]:
            print(f"  {n:<11}{right[n]:>6} / {total[n]}")
    for c, r, bad, insn in wrong[:3]:
        want = f"{r.name}，展开成 {word(r):08x}  {rvsim.disasm(word(r))}" if r else "不合法"
        got = "报了不合法" if bad == "1" else f"{insn}  {rvsim.disasm(int(insn, 16))}" if re.fullmatch("[0-9a-f]{8}", insn) else insn
        print(f"  编码 {c:04x}：应当是 {want}；电路给出 {got}")
    n = len(CODES)
    print(f"{'FAIL' if wrong else 'PASS'}  {n} 种编码，对了 {n - len(wrong)} 种，错了 {len(wrong)} 种")
    return 1 if wrong else 0


def gnu() -> int:
    """GNU 的反汇编器：合不合法、是哪条指令、每个操作数，都要和表一致"""
    prefix = riscv_prefix() or sys.exit("没有找到 RISC-V 编译器；运行 python3 tools/setup.py --riscv 安装")
    Path("build").mkdir(exist_ok=True)
    Path("build/all.s").write_text(".option rvc\n" + "\n".join(f".insn 2, {c:#06x}" for c in CODES) + "\n")
    subprocess.run([prefix + "as", "-march=rv32imc" + ("_zcb" if WITH_ZCB else ""), "-mabi=ilp32", "-o", "build/all.o", "build/all.s"], env=tool_env(), check=True)
    out = subprocess.run([prefix + "objdump", "-d", "-z", "-M", "no-aliases,numeric", "build/all.o"], env=tool_env(), check=True, capture_output=True, text=True).stdout
    text = {int(a, 16): t.strip() for a, t in re.findall(r"^\s*([0-9a-f]+):\t[0-9a-f]{4}\s+\t?(.*)$", out, re.M)}
    diff, legal, custom = [], 0, 0
    for k, c in enumerate(CODES):
        r, t = expand(c), re.sub(r"\s*[<#].*", "", text[2 * k])
        # 只是写法不同的先统一：移位量它写十六进制；移 0 位另有名字 c.slli64；c.nop 它写成 c.addi x0
        t = re.sub(r"^(c\.s[lr][la]i)64\t(\w+)$", r"\1\t\2,0", t)
        t = re.sub(r"^(c\.s[lr][la]i\t\w+,)0x([0-9a-f]+)$", lambda m: f"{m[1]}{int(m[2], 16)}", t)
        if r is None:
            # 两种编码手册说不合法，GNU 照样打印：移 32 位以上（在 RV32 里留给自定义扩展），栈指针加 0（保留）
            if re.match(r"c\.s[lr][la]i\t\w+,(3[2-9]|[4-6]\d)$", t) or t == "c.addi16sp\tx2,0":
                custom += 1
            elif not t.startswith(".") and not t.startswith("c.unimp"):
                diff.append((c, "不合法", t))
            continue
        legal += 1
        if r.name == "c.nop":
            mine = f"c.addi\tx0,{r.imm}"
        else:
            show = {"rd": f"x{r.rd}", "rs1": f"x{r.rs1}", "rs2": f"x{r.rs2}", "sp": "x2", "imm": str(r.imm), "hi20": f"{(r.imm >> 12) & 0xFFFFF:#x}",
                    "target": f"{(2 * k + r.imm) & 0xFFFFFFFF:x}"}
            mine = f"{r.name}\t{re.sub('[a-z]+[0-9]*', lambda m: show[m.group()], r.operands).replace(', ', ',')}".strip()
        if mine != t:
            diff.append((c, mine.replace("\t", " "), t.replace("\t", " ")))
    for c, a, b in diff[:12]:
        print(f"  {c:04x}  表：{a:<28} GNU：{b}")
    print(f"{custom} 种手册说不合法、GNU 却照样打印（移 32 位以上，栈指针加 0），不算在内")
    print(f"{'FAIL' if diff else 'PASS'}  {len(CODES)} 种编码，合法的 {legal} 种，和 GNU 的反汇编器不一致的 {len(diff)} 种")
    return 1 if diff else 0


def show(codes: list[str]) -> int:
    for t in codes:
        c = int(t, 16)
        r = rv_rvc.expand(c)
        print(f"{c:04x}  {c >> 13:03b} {c >> 2 & 0x7FF:011b} {c & 3:02b}  " + (f"{rvsim.disasm(c):<22} = {word(r):08x}  {rvsim.disasm(word(r))}" if r else "不合法"))
    return 0


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "judge":
        sys.exit(judge(sys.argv[2]))
    if mode == "gnu":
        sys.exit(gnu())
    if mode == "show":
        sys.exit(show(sys.argv[2:]))
    print(__doc__)
    sys.exit(2)
