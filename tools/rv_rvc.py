"""rv_rvc —— RV32C 压缩指令：一张表，模拟器用它译码，汇编器用它编码。

每条 16 位指令都等价于一条 32 位指令。表里每行四列：助记符、编码、汇编里的操作数、等价的那条指令。
编码照抄手册的写法，从位 15 写到位 0：
    010               固定的位
    rd rs1 rs2        5 位的寄存器号；rd/rs1 表示同一个寄存器又读又写
    rd' rs1' rs2'     3 位的寄存器号，表示 x8 – x15
    imm[5:4|2]        立即数的第 5、4、2 位依次放在这里；uimm 是无符号的，imm 按最高位做符号扩展

    expand(0x0505)                      → Rvc(name="c.addi", like="addi", rd=10, rs1=10, imm=1, …)
    encode("c.addi", rd=10, rs1=10, imm=1)  → 0x0505
    compress("addi", 10, 10, 0, 1)      → 0x0505      给 32 位指令找一条等价的压缩指令
三个函数在不合法、放不下的时候都返回 None。
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# 等价的指令：名字，再是 rd、rs1、rs2 从哪里来（数字是固定的寄存器号）
TABLE = """
c.addi4spn ; 000 uimm[5:4|9:6|2|3] rd' 00            ; rd, sp, imm   ; addi rd 2 0
c.lw       ; 010 uimm[5:3] rs1' uimm[2|6] rd' 00     ; rd, imm(rs1)  ; lw rd rs1 0
c.sw       ; 110 uimm[5:3] rs1' uimm[2|6] rs2' 00    ; rs2, imm(rs1) ; sw 0 rs1 rs2
c.nop      ; 000 imm[5] 00000 imm[4:0] 01            ; imm           ; addi 0 0 0
c.addi     ; 000 imm[5] rd/rs1 imm[4:0] 01           ; rd, imm       ; addi rd rd 0
c.jal      ; 001 imm[11|4|9:8|10|6|7|3:1|5] 01       ; target        ; jal 1 0 0
c.li       ; 010 imm[5] rd imm[4:0] 01               ; rd, imm       ; addi rd 0 0
c.addi16sp ; 011 imm[9] 00010 imm[4|6|8:7|5] 01      ; sp, imm       ; addi 2 2 0
c.lui      ; 011 imm[17] rd imm[16:12] 01            ; rd, hi20      ; lui rd 0 0
c.srli     ; 100 0 00 rd'/rs1' uimm[4:0] 01          ; rd, imm       ; srli rd rd 0
c.srai     ; 100 0 01 rd'/rs1' uimm[4:0] 01          ; rd, imm       ; srai rd rd 0
c.andi     ; 100 imm[5] 10 rd'/rs1' imm[4:0] 01      ; rd, imm       ; andi rd rd 0
c.sub      ; 100 0 11 rd'/rs1' 00 rs2' 01            ; rd, rs2       ; sub rd rd rs2
c.xor      ; 100 0 11 rd'/rs1' 01 rs2' 01            ; rd, rs2       ; xor rd rd rs2
c.or       ; 100 0 11 rd'/rs1' 10 rs2' 01            ; rd, rs2       ; or rd rd rs2
c.and      ; 100 0 11 rd'/rs1' 11 rs2' 01            ; rd, rs2       ; and rd rd rs2
c.j        ; 101 imm[11|4|9:8|10|6|7|3:1|5] 01       ; target        ; jal 0 0 0
c.beqz     ; 110 imm[8|4:3] rs1' imm[7:6|2:1|5] 01   ; rs1, target   ; beq 0 rs1 0
c.bnez     ; 111 imm[8|4:3] rs1' imm[7:6|2:1|5] 01   ; rs1, target   ; bne 0 rs1 0
c.slli     ; 000 0 rd/rs1 uimm[4:0] 10               ; rd, imm       ; slli rd rd 0
c.lwsp     ; 010 uimm[5] rd uimm[4:2|7:6] 10         ; rd, imm(sp)   ; lw rd 2 0
c.jr       ; 100 0 rs1 00000 10                      ; rs1           ; jalr 0 rs1 0
c.mv       ; 100 0 rd rs2 10                         ; rd, rs2       ; add rd 0 rs2
c.ebreak   ; 100 1 00000 00000 10                    ;               ; ebreak 0 0 0
c.jalr     ; 100 1 rs1 00000 10                      ; rs1           ; jalr 1 rs1 0
c.add      ; 100 1 rd/rs1 rs2 10                     ; rd, rs2       ; add rd rd rs2
c.swsp     ; 110 uimm[5:2|7:6] rs2 10                ; rs2, imm(sp)  ; sw 0 2 rs2
"""
NONZERO_IMM = {"c.addi4spn", "c.addi16sp", "c.lui"}      # 立即数为 0 的编码是保留的（非法）
NONZERO_REG = {"c.lwsp": "rd", "c.jr": "rs1"}            # 这个寄存器号为 0 的编码是保留的（非法）


@dataclass(frozen=True)
class Rvc:
    """一条压缩指令展开之后的样子。"""
    name: str           # c.addi
    like: str           # 等价的 32 位指令：addi
    rd: int
    rs1: int
    rs2: int
    imm: int            # 已经做过符号扩展
    operands: str       # 汇编里操作数的写法


class Row:
    """表里的一行：把编码的写法拆成“固定的位、寄存器字段、立即数的各位”。"""

    def __init__(self, line: str):
        self.name, layout, self.operands, like = (col.strip() for col in line.split(";"))
        self.like, *self.regs = like.split()
        self.mask = self.match = 0
        self.fields: dict[str, tuple[int, int]] = {}     # 寄存器字段 → (最低位在哪, 宽度)
        self.imm: list[tuple[int, int]] = []             # (在指令里的位置, 是立即数的第几位)
        self.signed = " imm[" in layout
        at = 16
        for piece in layout.split():
            if re.fullmatch("[01]+", piece):
                at -= len(piece)
                self.mask |= ((1 << len(piece)) - 1) << at
                self.match |= int(piece, 2) << at
            elif "[" in piece:
                for part in piece[piece.index("[") + 1:-1].split("|"):
                    hi, _, lo = part.partition(":")
                    for bit in range(int(hi), int(lo or hi) - 1, -1):
                        at -= 1
                        self.imm.append((at, bit))
            else:
                width = 3 if "'" in piece else 5
                at -= width
                self.fields[piece.replace("'", "").split("/")[0]] = (at, width)
        assert at == 0, f"{self.name} 的编码不是 16 位"
        self.sign_bit = max((bit for _, bit in self.imm), default=0)

    def limits(self) -> tuple[int, int, int]:
        """立即数的最小值、最大值、步长（汇编器报错用）。"""
        step = 1 << min((bit for _, bit in self.imm), default=0)
        top = 1 << self.sign_bit
        return (-top, top - step, step) if self.signed else (0, 2 * top - step, step)

    def decode(self, c: int) -> Rvc | None:
        reg = {k: (c >> at & (1 << w) - 1) + (8 if w == 3 else 0) for k,
               (at, w) in self.fields.items()}
        imm = sum((c >> at & 1) << bit for at, bit in self.imm)
        if self.signed and imm >> self.sign_bit & 1:
            imm -= 2 << self.sign_bit
        if self.name in NONZERO_IMM and imm == 0 or reg.get(NONZERO_REG.get(self.name)) == 0:
            return None
        rd, rs1, rs2 = (int(r) if r.isdigit() else reg[r] for r in self.regs)
        return Rvc(self.name, self.like, rd, rs1, rs2, imm, self.operands)

    def encode(self, rd: int, rs1: int, rs2: int, imm: int) -> int | None:
        want, c = dict(rd=rd, rs1=rs1, rs2=rs2), self.match
        for k, (at, w) in self.fields.items():
            r = want[k] - (8 if w == 3 else 0)
            if not 0 <= r < 1 << w:
                return None
            c |= r << at
        for at, bit in self.imm:
            c |= (imm >> bit & 1) << at
        # 译回来核对：立即数放不下、固定的寄存器不对、碰上保留的编码，都在这里现形
        got, asked = expand(c), (self.name, rd, rs1, rs2, imm)
        return c if got and (got.name, got.rd, got.rs1, got.rs2, got.imm) == asked else None


ROWS = [Row(line) for line in TABLE.strip().split("\n")]
BY_NAME = {row.name: row for row in ROWS}
# 固定位多的先比：c.addi16sp 先于 c.lui，c.nop 先于 c.addi，c.jr 先于 c.mv，c.ebreak、c.jalr 先于 c.add
BY_DETAIL = sorted(ROWS, key=lambda row: bin(row.mask).count("1"), reverse=True)


def expand(c: int) -> Rvc | None:
    """译码一条 16 位指令；保留的、留给自定义扩展的、只属于 RV64 或浮点的编码返回 None。"""
    for row in BY_DETAIL:
        if c & row.mask == row.match:
            return row.decode(c)
    return None


def encode(name: str, rd: int = 0, rs1: int = 0, rs2: int = 0, imm: int = 0) -> int | None:
    return BY_NAME[name].encode(rd, rs1, rs2, imm)


def compress(name: str, rd: int, rs1: int, rs2: int, imm: int) -> int | None:
    """给一条 32 位指令找等价的压缩写法，选法和 GNU as 相同。"""
    if name == "addi" and imm == 0 and rd and rs1:
        name, rs1, rs2 = "add", 0, rs1                   # mv 压缩成 c.mv，它等价于 add rd, x0, rs2
    if name in ("add", "and", "or", "xor") and rs2 == rd != rs1 and rs1:
        rs1, rs2 = rs2, rs1                              # 可以交换的运算：让 rs1 就是 rd
    nop = (name, rs1, imm) == ("addi", 0, 0)
    hint = rd == 0 and name in ("addi", "lui", "slli", "srli", "srai", "add") and not nop
    if hint or name in ("slli", "srli", "srai") and imm == 0:
        return None                                      # 不改变任何状态的写法留给“提示”（HINT），不去动它
    for row in ROWS:
        if row.like == name:
            c = row.encode(rd, rs1, rs2, imm)
            if c is not None:
                return c
    return None
