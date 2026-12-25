#!/usr/bin/env python3
"""植入错误的清单：每一项只改一处，照现在的 rtl/ 生成 bugs/<模块>__<名字>.sv。

    python3 bugs/make.py            全部重新生成
    python3 bugs/make.py --list     列出来
    make bugs [B=名字]              看哪一道测试抓得住哪一个（结果在 results/bugs.txt）

L 开头的来自一位学习者公开的调试记录：同一颗五级流水线处理器上真实出现过的 24 个错误，这里逐个搬到 core_sys 上。
C 开头的是 core_sys 自己这类设计（cache、预测、总线、调试）容易犯的，其中有几个是写它的时候真的犯过的。
文件里不写错在哪；说明只在这张表里。改了 rtl/ 之后这里的原文可能对不上，脚本会报出来。
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RTL = HERE.parent / "rtl"

# (编号, 模块__名字, 原文, 改成, 错在哪, 需要的配置)；配置为空表示默认的 full
BUGS: list[tuple[str, str, str, str, str, str]] = [
    # ── 学习者的 24 个 ──
    ("L1", "core_sys__pcnext", "assign agu      = (from_reg ? op1 : x.pc) + x.imm;", "assign agu      = (from_reg ? op1 : x_seq) + x.imm;",
     "该用 pc 的地方用了下一条的 pc：auipc、jal 大了 4", ""),
    ("L2", "fetch__resetpc", "        if (rst)        d_pc <= RESET_PC;", "        if (rst)        d_pc <= 32'd0;", "复位地址和程序链接的地址不同", ""),
    ("L3", "fetch__halforder", "    assign hi      = at_half ? q1.word[15:0] : q0.word[31:16];", "    assign hi      = at_half ? q1.word[31:16] : q0.word[31:16];",
     "拼指令时两个半字的次序弄错", ""),
    ("L4", "decode__writex0", "        ctrl.reg_we = writes && (insn[11:7] != 5'd0);", "        ctrl.reg_we = writes;", "写 x0 的指令也带着写使能，会被 forwarding", ""),
    ("L5", "decode__bit25", "if (funct7 == 7'b0000001 && M_EXT) ctrl.muldiv = 1'b1;", "if (funct7 != 7'b0000001 && M_EXT) ctrl.muldiv = 1'b1;",
     "区分普通运算和乘除的那一位判断反了", ""),
    ("L6", "core_sys__jalbranch", "assign x_taken  = x.ctrl.jal || x.ctrl.jalr ||", "assign x_taken  = (x.ctrl.jal && cond) || x.ctrl.jalr ||", "把 jal 当成要看条件的分支", ""),
    ("L7", "decode__lui", "                ctrl.alu_op = sys_pkg::ALU_B;\n                imm         = imm_u;", "                ctrl.alu_op = sys_pkg::ALU_ADD;\n                imm         = imm_u;",
     "lui 的结果取自加法，而不是立即数本身", ""),
    ("L8", "core_sys__storedata", "                m.rs2_data  <= op2;", "                m.rs2_data  <= op1;", "store 写出去的是 rs1", ""),
    ("L9", "decode__storeimm", "                imm           = imm_s;\n", "", "store 的偏移用错了立即数格式", ""),
    ("L10", "core_sys__ramaddr", ".clk, .rst, .x_addr (agu),", ".clk, .rst, .x_addr (m.addr),", "D-cache 的地址晚了一个周期才送进 RAM", ""),
    ("L11", "core_sys__killedstore", "    assign lsu_active = m_live && m_is_mem;", "    assign lsu_active = m.valid && m_is_mem;", "被中断取消的 store 照样写了存储器", ""),
    ("L12", "core_sys__loadready", "m.ready     <= !(x.ctrl.load || x.ctrl.atomic", "m.ready     <= !(x.ctrl.atomic", "load 没有告诉后面“结果还没好”，后一条不等", ""),
    ("L13", "fetch__pcruns", "        else if (d_go)  d_pc <= d_next;", "        else if (d_valid) d_pc <= d_next;", "D 段被卡住时 pc 照样往前走", ""),
    ("L14", "fetch__latejump", "        if (flush)         f1_pc = flush_pc;\n        else if (d_turn)   f1_pc = d_turn_pc;",
     "        if (d_turn)        f1_pc = d_turn_pc;\n        else if (flush)    f1_pc = flush_pc;", "已经作废的跳转还能改向", "bp1"),
    ("L15", "muldiv__stuck", "        end else if (take) begin\n            busy <= 1'b0;", "        end else if (take && div_q) begin\n            busy <= 1'b0;",
     "乘法算完之后，等待的状态没有解除", "slowmul"),
    ("L16", "muldiv__stale", "                    hi    <= '0;\n", "", "第二次乘法从上一次剩下的状态开始", "slowmul"),
    ("L17", "muldiv__mulh", "                high <= (op[1:0] != 2'b00);", "                high <= (op[1:0] == 2'b11);", "mulh、mulhsu 返回了低 32 位", ""),
    ("L18", "muldiv__hsu", "assign a_signed = is_div ? !op[0] : (op[1:0] != 2'b11);", "assign a_signed = is_div ? !op[0] : (op[1:0] != 2'b10);", "mulhu 和 mulhsu 弄反", ""),
    ("L19", "muldiv__onemore", "                left     <= 6'd32;", "                left     <= 6'd33;", "多算了一步", ""),
    ("L20", "core_sys__mulready", " || x.ctrl.custom\n                                 || (x.ctrl.muldiv && !md_slow));", " || x.ctrl.custom);",
     "乘法还没出结果就允许 forwarding", ""),
    ("L21", "muldiv__midsign", "{{13{mid[34]}}, mid};", "{13'b0, mid};", "部分积是负数时，符号没有扩展", ""),
    ("L22", "muldiv__negquot", "(neg_q ? -lo : lo);", "(neg_q ? ~lo : lo);", "商是负数时少减了 1", ""),
    ("L23", "decode__csrsrc", "imm           = funct3[2] ? {27'b0, insn[19:15]} : 32'd0;", "imm           = funct3[2] ? {27'b0, insn[19:15]} : imm_i;",
     "写进 CSR 的不是 rs1，而是 ALU 顺手算出来的数", ""),
    ("L24", "alu__sllones", "            sys_pkg::ALU_SLL:  y = a << b[4:0];", "            sys_pkg::ALU_SLL:  y = ~(~a << b[4:0]);", "左移补进来的是 1", ""),
    # ── 流水线、forwarding ──
    ("C1", "core_sys__refresh", "            x.rs1_data <= op1;\n            x.rs2_data <= op2;\n        end\n    end\n\n    // ─────────────────────────",
     "            x.rs2_data <= op2;\n        end\n    end\n\n    // ─────────────────────────", "X 等待时没有收下已经离开的那条指令的结果", ""),
    ("C2", "core_sys__fwdorder", "assign op1      = from_m1 ? m.result : (w_we && w_rd == x.rs1) ? w_data : x.rs1_data;",
     "assign op1      = (w_we && w_rd == x.rs1) ? w_data : from_m1 ? m.result : x.rs1_data;", "forwarding 的先后弄反：拿到的是更老的值", ""),
    ("C3", "muldiv__nokill", "        if (rst || kill) begin\n            busy <= 1'b0;", "        if (rst) begin\n            busy <= 1'b0;", "flush 时没有停掉算到一半的除法", ""),
    # ── 取指与预测 ──
    ("C4", "core_sys__onlycf", "assign wrong = m_new && m_live && !exc && m.next_pc != m.pred_next && !m.dbg;",
     "assign wrong = m_new && m_live && !exc && is_cf && m.next_pc != m.pred_next && !m.dbg;", "只核对分支指令：普通指令被当成分支猜走了，没有人发现", ""),
    ("C5", "core_sys__replayexc", "x.exc       <= !d.replay && (d.fault || d.bad_c || d_illegal);", "x.exc       <= d.fault || d.bad_c || d_illegal;",
     "replay 的半条指令被当成非法指令，BTB 的记录没有抹掉：原地打转", ""),
    ("C6", "fetch__faulthi", "        d.fault_hi  = !q0.err;", "        d.fault_hi  = 1'b0;", "第二个半字取指出错时，mtval 少了 2", ""),
    ("C7", "icache__victim", "state == CLEAR || (req_line && state == REQ)\n", "state == CLEAR\n",
     "换行时没有先把旧 tag 作废：填到一半的行会命中", ""),
    ("C8", "icache__errline", "    assign tag_valid = state == DATA && !bad && !r_err;", "    assign tag_valid = state == DATA;", "取错了的行也标成有效", ""),
    ("C9", "icache__lookok", "    assign look   = f2_valid && cached && look_ok && state != CLEAR;", "    assign look   = f2_valid && cached && state != CLEAR;",
     "读写撞上同一个地址时，把作废的数据当真", ""),
    ("C10", "icache__specdev", "f2_room && (f2_pc[31] || nonspec);", "f2_room;", "猜错的路径上也去读设备区", ""),
    # ── D-cache、写缓冲 ──
    ("C11", "dcache__nodirty", "assign mark_dirty = WB && store_hit && !hit_dirty;", "assign mark_dirty = WB && store_hit && !hit_dirty && strb[0];",
     "拿最低的字节使能当作“写了没有”：只写高位字节的 sb、sh 没有把行标成脏的，换出时改动就丢了", ""),
    ("C12", "dcache__copylate", "    assign copying = WB && !copy_cnt[OW];", "    assign copying = WB && !copy_cnt[OW] && !(state == REFILL && fill_wait);",
     "换出的行抄得太晚：存储器快的时候，refill 的字先到", ""),
    ("C13", "dcache__lookok", "    assign look   = req && cached && look_ok && state == READY;", "    assign look   = req && cached && state == READY;", "store 之后马上读同一个字，读到作废的数据", ""),
    ("C14", "dcache__norder", "    assign fill      = miss && (!we || WB) && wb_idle;", "    assign fill      = miss && (!we || WB) && !wb_full;",
     "读存储器没有等写缓冲排空：读到旧值", "wt_buf"),
    ("C15", "dcache__errtag", "assign tag_we     = mark_dirty || scan_clear || fill_bad\n", "assign tag_we     = mark_dirty || scan_clear\n", "refill 出错以后，那一行仍然算有效", ""),
    ("C16", "dcache__bootdirty", "assign scan_clear = (state == SCAN_CHECK && (boot || !way_dirty[scan_way]))", "assign scan_clear = (state == SCAN_CHECK && !way_dirty[scan_way])",
     "复位后把 RAM 里的随机内容当成脏行写了出去", ""),
    # ── fence.i、原子操作 ──
    ("C17", "core_sys__synctorder", "            SYNC_IDLE: if (is_fence_i || (dbg_resume && drained)) sync <= SYNC_DATA;\n            SYNC_DATA: if (dc_flush_done) sync <= SYNC_INSN;\n            SYNC_INSN: if (ic_inval_done) sync <= SYNC_DONE;",
     "            SYNC_IDLE: if (is_fence_i || (dbg_resume && drained)) sync <= SYNC_INSN;\n            SYNC_DATA: if (dc_flush_done) sync <= SYNC_DONE;\n            SYNC_INSN: if (ic_inval_done) sync <= SYNC_DATA;",
     "fence.i 先作废 I-cache、后写回 D-cache：中间又把旧指令取了进来", ""),
    ("C18", "core_sys__irqmid", "    assign m_new    = m.valid && m_first;", "    assign m_new    = m.valid;", "指令在 M 段做到一半也响应中断：设备读了两次", ""),
    ("C19", "lsu__resvkeep", "            if (drop_resv || (active && done && is_sc)) resv_valid <= 1'b0;", "            if (active && done && is_sc) resv_valid <= 1'b0;",
     "进 trap 时没有作废预约", ""),
    ("C20", "lsu__amominu", ": (old_word[31] != funct5[3]);", ": old_word[31];", "amominu、amomaxu 按有符号比较", ""),
    # ── CSR、trap ──
    ("C21", "csr__mpie", "            mpie   <= mie;\n            mie    <= 1'b0;", "            mpie   <= 1'b0;\n            mie    <= 1'b0;", "进 trap 时没有记下中断开关原来的状态", ""),
    ("C22", "csr__mprv", "            if (mpp != sys_pkg::PRIV_M) mprv <= 1'b0;\n", "", "mret 回 U 态时没有清 MPRV", ""),
    ("C23", "core_sys__trapcount", ".retire (commit && !m.dbg),", ".retire ((commit || trap) && !m.dbg),", "引发异常的指令也算进了 minstret", ""),
    ("C24", "core_sys__wfiirq", "                      && m.ctrl.sys != sys_pkg::SYS_WFI;", ";", "中断算在 wfi 头上：回来以后又等一次", ""),
    ("C25", "csr__uirq", "assign irq_take  = irq_wake && (mie || priv != sys_pkg::PRIV_M);", "assign irq_take  = irq_wake && mie;", "U 态里也要看 MIE：该响应的中断没有响应", ""),
    ("C28", "csr__priority", "active[0] ? sys_pkg::IRQ_SOFTWARE : sys_pkg::IRQ_TIMER;", "!active[1] ? sys_pkg::IRQ_SOFTWARE : sys_pkg::IRQ_TIMER;",
     "软件中断和定时器中断同时来时，先响应了定时器", ""),
    ("C29", "csr__mipread", "            12'h344: rdata = irq_bits(ip);", "            12'h344: rdata = irq_bits(ip & ie);", "mip 读出来的是“打开了而且在请求”，不是“在请求”", ""),
    ("C30", "csr__cyclestall", "            mcycle <= mcycle + 64'd1;", "            if (retire) mcycle <= mcycle + 64'd1;", "mcycle 只在提交指令的周期加 1", ""),
    ("C33", "csr__lines", "    always_ff @(posedge clk) ip <= rst ? 3'b0 : {irq_external, irq_timer, irq_software};",
     "    always_ff @(posedge clk) ip <= rst ? 3'b0 : {irq_external, irq_software, irq_timer};", "软件中断和定时器中断的两根线接反了", ""),
    ("C34", "csr__sticky", "    always_ff @(posedge clk) ip <= rst ? 3'b0 : {irq_external, irq_timer, irq_software};",
     "    always_ff @(posedge clk)\n        ip <= rst ? 3'b0 : {irq_external, irq_timer, irq_software} | (ip & {3{!(trap && trap_irq)}});",
     "请求被锁存了下来：handler 已经撤掉，mret 之后还要再响应一次", ""),
    ("C37", "fetch__nonspec", "    assign nonspec = drained && !d_valid;", "    assign nonspec = drained && count == 3'd0;",
     "uncached 区里跨两个字的指令：后半条永远不去取，处理器停住（真的发生过）", ""),
    ("C38", "fetch__speculate", "    assign nonspec = drained && !d_valid;", "    assign nonspec = drained;", "D 段还有完整的指令没有执行，就去取设备区的下一个字", ""),
    ("C35", "csr__cyclecarry", "            mcycle <= mcycle + 64'd1;", "            mcycle[31:0] <= mcycle[31:0] + 32'd1;", "mcycle 的低半满了，没有向高半进位", ""),
    ("C36", "csr__timeh", "            2'd1:    count = mtime;", "            2'd1:    count = {32'b0, mtime[31:0]};", "timeh 总是读出 0", ""),
    ("C31", "core_sys__customkill", ".start (m_first && m_live && m.ctrl.custom && !custom_bad),",
     ".start (m_first && m.valid && m.ctrl.custom && !custom_bad),", "被中断取消的自定义指令也给了 start：累加器多加了一次", "custom_test"),
    ("C32", "core_sys__customready", " || x.ctrl.csr || x.ctrl.custom\n", " || x.ctrl.csr\n", "自定义指令还没有结果就允许 forwarding", "custom_test"),
    # ── 调试 ──
    ("C26", "debug__stepcause", ": step_done ? CAUSE_STEP : CAUSE_TRIGGER;", ": t_hit != 2'b00 ? CAUSE_TRIGGER : CAUSE_STEP;", "单步停在断点地址上时，报成了触发器", ""),
    ("C27", "core_sys__resumeflush", "sync <= SYNC_DATA;\n            SYNC_DATA: if (dc_flush_done)", "sync <= dbg_resume ? SYNC_DONE : SYNC_DATA;\n            SYNC_DATA: if (dc_flush_done)",
     "从调试态恢复时没有同步 I-cache：刚写进去的断点不起作用", ""),
]


def generate(only: str = "") -> list[str]:
    made = []
    for number, name, old, new, _, _ in BUGS:
        if only and only not in (number, name):
            continue
        source = (RTL / f"{name.split('__')[0]}.sv").read_text(encoding="utf-8")
        if source.count(old) != 1:
            raise SystemExit(f"{number} {name}：原文在 rtl/ 里出现了 {source.count(old)} 次，应当恰好 1 次。清单要跟着 rtl/ 改")
        (HERE / f"{name}.sv").write_text(source.replace(old, new), encoding="utf-8")
        made.append(name)
    if not made:
        raise SystemExit(f"清单里没有 {only}")
    return made


if __name__ == "__main__":
    if "--list" in sys.argv:
        for number, name, _, _, why, config in BUGS:
            print(f"{number:<4} {name:<24} {why}" + (f"（配置 {config}）" if config else ""))
    else:
        print(f"生成了 {len(generate())} 个文件")
