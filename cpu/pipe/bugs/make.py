"""重新生成本目录里改坏的流水线（python3 -B bugs/make.py）。先别看这个文件：练习要你用测试把错误找出来。"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tb"))
from mkbug import make  # noqa: E402

CORE = "../core_pipe.sv"
TEXT = (HERE / CORE).read_text(encoding="utf-8")


def edits(*pairs: tuple[str, str]) -> tuple[str, str]:
    """一个错误要动几处时：把从第一处到最后一处的整段文字一起换掉（mkbug 只认“换一段”）。"""
    spots = sorted((TEXT.index(old), old, new) for old, new in pairs)
    for old, _ in pairs:
        if TEXT.count(old) != 1:
            sys.exit(f"要替换的文字出现了 {TEXT.count(old)} 次（应为 1 次）：{old[:60]}")
    a, b = spots[0][0], spots[-1][0] + len(spots[-1][1])
    whole, at = "", a
    for pos, old, new in spots:
        whole += TEXT[at:pos] + new
        at = pos + len(old)
    return TEXT[a:b], whole + TEXT[at:b]


# flush、stall 时只把 valid 清掉，别的照样装进 ID/EX：本身没有错，只要后面每一处都记得看 valid
ONLY_VALID = ("""        if (rst || kill || stall || !if_id.valid) begin
            id_ex <= '0;                                  // bubble
        end else begin
            id_ex.valid    <= 1'b1;""",
              """        if (rst) begin
            id_ex <= '0;
        end else begin
            id_ex.valid    <= if_id.valid && !kill && !stall;""")

make(HERE, [
    # ── 上篇：没有跟着指令走的信号 ──
    (CORE, "rdnow", ".waddr  (mem_wb.rd),", ".waddr  (if_id.insn[11:7]),"),
    # ── 下篇的表：A – J ──
    # A：MEM、WB 两段都能 forwarding 时，选了旧的（WB 段）
    (CORE, "fwdprio", "assign ex_rs1_data = fwd1_mem ? ex_mem.result : fwd1_wb ? mem_wb.wb_data : id_ex.rs1_data;",
     "assign ex_rs1_data = fwd1_wb ? mem_wb.wb_data : fwd1_mem ? ex_mem.result : id_ex.rs1_data;"),
    # B：load-use 的检测漏了 rs2
    (CORE, "loaduse2", "&& ((id_ctrl.uses_rs1 && id_rs1 == id_ex.rd) ||\n                          (id_ctrl.uses_rs2 && id_rs2 == id_ex.rd));",
     "&& (id_ctrl.uses_rs1 && id_rs1 == id_ex.rd);"),
    # C：flush 只作废了 IF 段的那一条
    (CORE, "flush1", "if (rst || kill || stall || !if_id.valid) begin", "if (rst || stall || !if_id.valid) begin"),
    # D：存数指令要写出去的数据没有走 forwarding
    (CORE, "storefwd", "ex_mem.store_data <= ex_rs2_data;", "ex_mem.store_data <= id_ex.rs2_data;"),
    # E：寄存器堆不能同一个周期先写后读
    (CORE, "bypass", "regfile #(.BYPASS (BYPASS)) u_regs (", "regfile #(.BYPASS (1'b0)) u_regs ("),
    # F：stall 时 PC 没有停住
    (CORE, "stallpc", "else if (!stall && !stopped)  pc <= pc + 32'd4;", "else if (!stopped)            pc <= pc + 32'd4;"),
    # G：从 WB 段给第二个操作数 forwarding 时忘了排除 x0
    (CORE, "fwdx0", "                      && mem_wb.rd != 5'd0 && mem_wb.rd == id_ex.rs2;", "                      && mem_wb.rd == id_ex.rs2;"),
    # H：stall 时没有往 EX 塞 bubble，被卡住的那条执行了两遍
    (CORE, "nobubble", "if (rst || kill || stall || !if_id.valid) begin", "if (rst || kill || !if_id.valid) begin"),
    # I：作废时只清 valid，而改向的条件忘了看它：被作废的跳转照样改了 PC
    (CORE, "deadjump", *edits(ONLY_VALID, ("assign redirect = id_ex.valid && (id_ex.ctrl.jump || (id_ex.ctrl.branch && cond));", "assign redirect = id_ex.ctrl.jump || (id_ex.ctrl.branch && cond);"))),
    # J：作废时只清 valid，而寄存器堆的写使能忘了看它：被作废的指令照样写寄存器
    (CORE, "ghost", *edits(ONLY_VALID, (".we     (mem_wb.valid && mem_wb.ctrl.reg_we),", ".we     (mem_wb.ctrl.reg_we),"))),
    # ── 会停住的一份（不在表里，make fv ALIVE=1 用它）：stall 时让 ID/EX 也停住，bubble 塞进了 EX/MEM ──
    (CORE, "hang", *edits(("        if (rst || kill || stall || !if_id.valid) begin\n            id_ex <= '0;                                  // bubble\n        end else begin",
                           "        if (rst || kill || (!stall && !if_id.valid)) begin\n            id_ex <= '0;                                  // bubble\n        end else if (!stall) begin"),
                          ("ex_mem.valid      <= id_ex.valid;", "ex_mem.valid      <= id_ex.valid && !stall;"))),
    # ── 不算错、只是慢的两份 ──
    # S1：EX 段只要是取数指令就停一个周期，不管后一条用不用它
    (CORE, "slow1", """    assign load_use = id_ex.valid && id_ex.ctrl.mem_re && id_ex.rd != 5'd0
                      && ((id_ctrl.uses_rs1 && id_rs1 == id_ex.rd) ||
                          (id_ctrl.uses_rs2 && id_rs2 == id_ex.rd));""",
     "    assign load_use = id_ex.valid && id_ex.ctrl.mem_re;"),
    # S2：分支不管成不成立都改向，不成立时改到它的下一条
    (CORE, "slow2", """    assign redirect = id_ex.valid && (id_ex.ctrl.jump || (id_ex.ctrl.branch && cond));
    assign target   = {alu_y[31:1], alu_y[0] && !id_ex.ctrl.jalr};""",
     """    assign redirect = id_ex.valid && (id_ex.ctrl.jump || id_ex.ctrl.branch);
    assign target   = (id_ex.ctrl.branch && !cond) ? ex_pc4 :
                      {alu_y[31:1], alu_y[0] && !id_ex.ctrl.jalr};"""),
])
