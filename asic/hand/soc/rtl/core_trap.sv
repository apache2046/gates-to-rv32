// 手工改过的 core_trap：端口、每条指令的效果、每个周期谁退休，都和 cpu/trap/core_trap.sv 一样，改的是同样的事用多少电路去做。
//
//   ① 级间寄存器配时钟门控；bubble 只清 valid，数据留着旧值，反正没有人看
//   ② forwarding 选哪一路，提前一个周期在 ID 段比好（见 asic/sta）；load_use 和它共用一组比较器
//   ③ 要写的是不是 x0，在 ID 段并进 reg_we，后面五处比较 “rd != 0” 全都不要了
//   ④ 异常要带走的东西不另设寄存器：机器码借存数那一格走，跳转的目标借结果那一格走
//   ⑤ 返回地址 pc + 4 就是紧跟在后面的那条指令的地址，IF/ID 里现成就有
//   ⑥ 分支的三种比较合用一条进位链
//   ⑦ PC 只存 30 位，最低两位永远是 0
//   ⑧ 选择器写成“一根线管一路”的与或形式，复位就是谁也不选
/* verilator lint_off UNUSEDPARAM */
module core_trap #(
    parameter logic [31:0] RESET_PC = 32'h0000_0000,
    parameter bit          FORWARD  = 1'b1,             // 这四个开关只为了和原来的端口一致，必须全开
    parameter bit          STALL    = 1'b1,
    parameter bit          FLUSH    = 1'b1,
    parameter bit          BYPASS   = FORWARD,
    parameter bit          EBREAK_HALTS = 1'b1
) (
/* verilator lint_on UNUSEDPARAM */
    input  logic        clk,
    input  logic        rst,
    output logic [31:0] imem_addr,
    input  logic [31:0] imem_rdata,
    output logic [31:0] dmem_addr,
    output logic        dmem_re,
    output logic [31:0] dmem_wdata,
    output logic [3:0]  dmem_wstrb,
    input  logic [31:0] dmem_rdata,
    input  logic        irq_software,
    input  logic        irq_timer,
    input  logic        irq_external,
    input  logic [63:0] mtime,
    output logic        halt,
    output logic        illegal,
    output rv_pkg::retire_t ret
);
    // EX 段要用的控制信号：译码器给的十几根里，后面真的用得到的
    typedef struct packed {
        logic       reg_we;                             // 要写，而且不是写 x0
        logic       a_rs1, a_pc;                        // ALU 的 a 取哪一个；都不选就是 0
        logic       b_imm;
        logic [3:0] alu_op;
        logic       wb_mem, wb_pc4;
        logic       mem_re, mem_we;
        logic       branch, jump, halt;
        logic       csr, csr_wen, mret, exc;
        logic [3:0] cause;
    } ex_t;

    // MEM 段还要用的
    typedef struct packed {
        logic       reg_we, wb_mem, mem_re, mem_we, halt;
        logic       csr, csr_wen, mret, exc;
        logic [3:0] cause;
        logic [2:0] funct3;
        logic [4:0] rd;
    } mem_t;

    logic        stall, kill, redirect, flush_all, take_trap, do_mret, ex_stop, stopped;
    logic        ifid_v, idex_v, exmem_v, memwb_v;      // 四个 valid：只有它们要复位、要清零
    logic [31:0] alu_y, trap_target, mepc;

    // ───────────────────────── IF ─────────────────────────
    logic [31:2] pc, pc_d;
    logic        s_trap, s_mret, s_jump, s_next;        // 下一个 PC 的四个来源，最多选一个
    assign s_trap = take_trap && !rst;
    assign s_mret = do_mret && !rst;
    assign s_jump = redirect && !flush_all && !rst;
    assign s_next = !(redirect || flush_all || rst);
    assign pc_d   = ({30{s_trap}} & trap_target[31:2]) | ({30{s_mret}} & mepc[31:2])
                  | ({30{s_jump}} & alu_y[31:2])       | ({30{s_next}} & (pc + 30'd1))
                  | ({30{rst}} & RESET_PC[31:2]);
    gated_reg #(30) u_pc (.clk, .en (!s_next || !(stall || stopped)), .d (pc_d), .q (pc));
    assign imem_addr = {pc, 2'b00};

    logic [31:2] ifid_pc;
    logic [31:0] insn;
    gated_reg #(62) u_ifid (.clk, .en (!stall), .d ({pc, imem_rdata}), .q ({ifid_pc, insn}));
    always_ff @(posedge clk) ifid_v <= !rst && !kill && (stall ? ifid_v : !stopped);

    // ───────────────────────── ID ─────────────────────────
    /* verilator lint_off UNUSEDSIGNAL */
    rv_pkg::ctrl_t dec;                                 // 其中 jalr 那一位用不到了
    /* verilator lint_on UNUSEDSIGNAL */
    logic [31:0]   id_imm, id_rs1_data, id_rs2_data;
    logic [4:0]    id_rs1, id_rs2, id_rd;
    decoder u_dec (.insn, .ctrl (dec), .imm (id_imm));
    assign id_rs1 = insn[19:15];
    assign id_rs2 = insn[24:20];
    assign id_rd  = insn[11:7];

    logic is_csr, is_ecall, is_mret, is_wfi, id_exc, plain, uses_rs1, uses_rs2;
    ex_t  id;
    assign is_csr   = (insn[6:0] == rv_pkg::OP_SYSTEM) && insn[13:12] != 2'b00;
    assign is_ecall = insn == 32'h0000_0073;
    assign is_mret  = insn == 32'h3020_0073;
    assign is_wfi   = insn == 32'h1050_0073;
    assign id_exc   = !is_csr && !is_mret && !is_wfi
                      && (is_ecall || dec.illegal || (dec.halt && !EBREAK_HALTS));
    assign plain    = !is_csr && !is_mret && !is_wfi && !id_exc;    // 照译码器说的做
    assign uses_rs1 = is_csr ? !insn[14] : plain && dec.uses_rs1;
    assign uses_rs2 = plain && dec.uses_rs2;

    always_comb begin
        id         = '0;
        id.reg_we  = (is_csr || (plain && dec.reg_we)) && id_rd != 5'd0;
        id.a_rs1   = dec.a_sel == rv_pkg::A_RS1;                    // 数据通路上的选择，算错了也没有人用，不必再与 plain
        id.a_pc    = dec.a_sel == rv_pkg::A_PC;
        id.b_imm   = dec.b_sel == rv_pkg::B_IMM;
        id.alu_op  = dec.alu_op;
        id.wb_mem  = dec.wb_sel == rv_pkg::WB_MEM;
        id.wb_pc4  = dec.wb_sel == rv_pkg::WB_PC4;
        id.mem_re  = plain && dec.mem_re;
        id.mem_we  = plain && dec.mem_we;
        id.branch  = plain && dec.branch;
        id.jump    = plain && dec.jump;
        id.halt    = plain && dec.halt;
        id.csr     = is_csr;
        id.csr_wen = insn[13:12] == 2'b01 || id_rs1 != 5'd0;
        id.mret    = is_mret;
        id.exc     = id_exc;
        id.cause   = is_ecall ? 4'd11 : dec.illegal ? 4'd2 : 4'd3;
    end

    logic        wb_we;
    logic [4:0]  memwb_rd;
    logic [31:0] wb_data;
    regfile #(.BYPASS (1'b1)) u_regs (
        .clk, .we (memwb_v && wb_we), .waddr (memwb_rd), .wdata (wb_data),
        .raddr1 (id_rs1), .rdata1 (id_rs1_data), .raddr2 (id_rs2), .rdata2 (id_rs2_data)
    );

    // 这条指令和前面两条撞上了没有。它进 EX 的时候，那两条正好在 MEM 和 WB：选哪一路现在就能定
    ex_t         ex;
    mem_t        mm;
    logic [31:0] ex_insn;
    logic        hit1_ex, hit2_ex, hit1_mm, hit2_mm;
    assign hit1_ex = idex_v  && ex.reg_we && ex_insn[11:7] == id_rs1;
    assign hit2_ex = idex_v  && ex.reg_we && ex_insn[11:7] == id_rs2;
    assign hit1_mm = exmem_v && mm.reg_we && mm.rd == id_rs1;
    assign hit2_mm = exmem_v && mm.reg_we && mm.rd == id_rs2;
    assign stall   = ifid_v && (ex.mem_re || ex.csr) && ((uses_rs1 && hit1_ex) || (uses_rs2 && hit2_ex));

    logic [31:2] ex_pc;
    logic [31:0] ex_imm, ex_r1, ex_r2;
    logic        f1_mem, f1_wb, f1_reg, f2_mem, f2_wb, f2_reg;
    gated_reg #(30) u_ex_pc  (.clk, .en (ifid_v), .d (ifid_pc),     .q (ex_pc));
    gated_reg #(32) u_ex_in  (.clk, .en (ifid_v), .d (insn),        .q (ex_insn));
    gated_reg #(32) u_ex_imm (.clk, .en (ifid_v), .d (id_imm),      .q (ex_imm));
    gated_reg #(32) u_ex_r1  (.clk, .en (ifid_v), .d (id_rs1_data), .q (ex_r1));
    gated_reg #(32) u_ex_r2  (.clk, .en (ifid_v), .d (id_rs2_data), .q (ex_r2));
    gated_reg #($bits(ex) + 6) u_ex_c (
        .clk, .en (ifid_v), .q ({ex, f1_mem, f1_wb, f1_reg, f2_mem, f2_wb, f2_reg}),
        .d ({id, hit1_ex, hit1_mm && !hit1_ex, !hit1_ex && !hit1_mm,
                 hit2_ex, hit2_mm && !hit2_ex, !hit2_ex && !hit2_mm})
    );
    always_ff @(posedge clk) idex_v <= ifid_v && !rst && !kill && !stall;

    // ───────────────────────── EX ─────────────────────────
    logic [31:0] mm_result, rs1, rs2, alu_a, alu_b;
    assign rs1   = ({32{f1_mem}} & mm_result) | ({32{f1_wb}} & wb_data) | ({32{f1_reg}} & ex_r1);
    assign rs2   = ({32{f2_mem}} & mm_result) | ({32{f2_wb}} & wb_data) | ({32{f2_reg}} & ex_r2);
    assign alu_a = ({32{ex.a_rs1}} & rs1) | ({32{ex.a_pc}} & {ex_pc, 2'b00});
    assign alu_b = ex.b_imm ? ex_imm : rs2;
    alu u_alu (.a (alu_a), .b (alu_b), .op (alu_pkg::alu_op_t'(ex.alu_op)), .y (alu_y));

    // 有符号的比较：两边的符号位都取反，就变成无符号的了。所以一条进位链够三种比较用
    logic [2:0] f3;
    logic       flip, lt, eq, cond, mis_pc;
    assign f3       = ex_insn[14:12];
    assign flip     = !f3[1];
    assign lt       = {rs1[31] ^ flip, rs1[30:0]} < {rs2[31] ^ flip, rs2[30:0]};
    assign eq       = rs1 == rs2;
    assign cond     = (f3[2] ? lt : eq) ^ f3[0];
    assign redirect = idex_v && (ex.jump || (ex.branch && cond));
    assign mis_pc   = redirect && alu_y[1];
    assign ex_stop  = idex_v && ex.halt && !flush_all;
    always_ff @(posedge clk) stopped <= !rst && (stopped || ex_stop);

    // 送进 EX/MEM 的两格数据。结果：CSR 指令是要写进去的数；jal / jalr 是返回地址，
    // 可是目标没对齐的时候返回地址没有人要，改放目标，好记进 mtval
    logic [31:0] ex_result, ex_store, mm_store;
    logic        r_link;
    assign r_link    = ex.wb_pc4 && !alu_y[1];
    assign ex_result = ex.csr ? (f3[2] ? {27'b0, ex_insn[19:15]} : rs1)
                              : r_link ? {ifid_pc, 2'b00} : alu_y;
    assign ex_store  = (ex.csr || ex.exc) ? ex_insn : rs2;          // 这两类指令不存数，格子空着，给机器码用

    mem_t ex_m;
    logic mm_mis_pc, mm_mis_pc_d;
    always_comb begin
        ex_m.reg_we  = ex.reg_we;
        ex_m.wb_mem  = ex.wb_mem;
        ex_m.mem_re  = ex.mem_re;
        ex_m.mem_we  = ex.mem_we;
        ex_m.halt    = ex.halt;
        ex_m.csr     = ex.csr;
        ex_m.csr_wen = ex.csr_wen;
        ex_m.mret    = ex.mret;
        ex_m.exc     = ex.exc || mis_pc;
        ex_m.cause   = mis_pc ? 4'd0 : ex.cause;
        ex_m.funct3  = f3;
        ex_m.rd      = ex_insn[11:7];
        mm_mis_pc_d = mis_pc;
    end
    logic [31:2] mm_pc;
    gated_reg #(32) u_mm_res (.clk, .en (idex_v), .d (ex_result), .q (mm_result));
    gated_reg #(32) u_mm_st  (.clk, .en (idex_v), .d (ex_store),  .q (mm_store));
    gated_reg #(30) u_mm_pc  (.clk, .en (idex_v), .d (ex_pc),     .q (mm_pc));
    gated_reg #($bits(mm) + 1) u_mm_c (.clk, .en (idex_v), .d ({ex_m, mm_mis_pc_d}), .q ({mm, mm_mis_pc}));
    always_ff @(posedge clk) exmem_v <= idex_v && !rst && !flush_all;

    // ───────────────────────── MEM ─────────────────────────
    logic        mis_mem, csr_bad, irq_pending, take_irq, take_exc, exc, bad_insn, load, store;
    logic [31:0] csr_rdata, irq_cause, exc_cause, exc_tval, trap_cause, load_data, wb_d;
    assign mis_mem   = (mm.mem_re || mm.mem_we)
                       && ((mm.funct3[0] && mm_result[0]) || (mm.funct3[1] && mm_result[1:0] != 2'b00));
    assign bad_insn  = mm.csr && csr_bad;
    assign exc       = mm.exc || mis_mem || bad_insn;
    assign exc_cause = mis_mem ? (mm.mem_we ? 32'd6 : 32'd4) : bad_insn ? 32'd2 : {28'b0, mm.cause};
    // mtval：没对齐的地址或目标在结果那一格，非法指令的机器码在存数那一格，其余的异常是 0
    assign exc_tval  = ({32{mis_mem || mm_mis_pc}} & {mm_result[31:1], mm_result[0] && mis_mem})
                       | ({32{!mis_mem && (bad_insn || (!mm_mis_pc && mm.cause == 4'd2))}} & mm_store);

    assign take_irq   = exmem_v && irq_pending && !mm.halt;
    assign take_exc   = exmem_v && exc && !take_irq;
    assign take_trap  = exmem_v && ((irq_pending && !mm.halt) || exc);
    assign do_mret    = exmem_v && mm.mret && !take_irq;
    assign flush_all  = take_trap || do_mret;
    assign trap_cause = take_irq ? irq_cause : exc_cause;

    csr u_csr (
        .clk, .rst,
        .addr (mm_store[31:20]), .op (mm.funct3[1:0]), .wen (mm.csr_wen), .src (mm_result),
        .commit (exmem_v && mm.csr && !take_trap), .rdata (csr_rdata), .bad (csr_bad),
        .trap (take_trap), .trap_pc ({mm_pc, 2'b00}), .trap_cause, .trap_tval (exc_tval & {32{!take_irq}}),
        .mret (do_mret), .trap_target, .mepc,
        .irq_software, .irq_timer, .irq_external, .irq_pending, .irq_cause,
        .retired (exmem_v && !take_trap), .mtime
    );

    assign load  = exmem_v && mm.mem_re && !take_trap;
    assign store = exmem_v && mm.mem_we && !take_trap;
    lsu u_lsu (
        .offset (mm_result[1:0]), .funct3 (mm.funct3), .we (store), .store_data (mm_store),
        .wstrb (dmem_wstrb), .wdata (dmem_wdata), .rdata (dmem_rdata), .load_data
    );
    assign dmem_addr = {mm_result[31:2], 2'b00};
    assign dmem_re   = load;
    assign wb_d      = mm.csr ? csr_rdata : mm.wb_mem ? load_data : mm_result;

    logic wb_halt;
    gated_reg #(32) u_wb_d (.clk, .en (exmem_v), .d (wb_d), .q (wb_data));
    gated_reg #(7)  u_wb_c (.clk, .en (exmem_v), .d ({mm.reg_we && !take_trap, mm.halt, mm.rd}), .q ({wb_we, wb_halt, memwb_rd}));
    always_ff @(posedge clk) memwb_v <= exmem_v && !take_irq && !rst;

    assign halt    = memwb_v && wb_halt;
    assign illegal = 1'b0;                              // 非法指令一律引发异常，从来不会走到这里
    assign kill    = redirect || ex_stop || flush_all;

    // ───────────────────────── 退休记录：只给验证看，综合时没有人用，整个删掉 ─────────────────────────
    rv_pkg::retire_t r_ex, r_mm, r_wb;
    logic [31:0]     intr_cause, size_bits;
    logic [3:0]      size;
    assign size      = (mm.funct3[1:0] == 2'b00) ? 4'b0001 : (mm.funct3[1:0] == 2'b01) ? 4'b0011 : 4'b1111;
    assign size_bits = {{8{size[3]}}, {8{size[2]}}, {8{size[1]}}, {8{size[0]}}};
    logic            r_uses1, r_uses2;
    gated_reg #(2) u_r_uses (.clk, .en (ifid_v), .d ({uses_rs1, uses_rs2}), .q ({r_uses1, r_uses2}));
    always_comb begin
        r_ex          = '0;
        r_ex.pc       = {ex_pc, 2'b00};
        r_ex.insn     = ex_insn;
        r_ex.next_pc  = ex_stop ? {ex_pc, 2'b00} : redirect ? {alu_y[31:1], 1'b0} : {ifid_pc, 2'b00};
        r_ex.rs1      = r_uses1 ? ex_insn[19:15] : 5'd0;
        r_ex.rs1_data = r_uses1 ? rs1 : 32'd0;
        r_ex.rs2      = r_uses2 ? ex_insn[24:20] : 5'd0;
        r_ex.rs2_data = r_uses2 ? rs2 : 32'd0;
        ret           = r_wb;
        ret.valid     = memwb_v;
    end
    always_ff @(posedge clk) begin
        if (rst)           intr_cause <= 32'd0;
        else if (take_irq) intr_cause <= irq_cause;
        else if (exmem_v)  intr_cause <= 32'd0;
        r_mm       <= r_ex;
        r_wb       <= r_mm;
        r_wb.trap  <= take_exc;
        r_wb.intr  <= intr_cause != 32'd0;
        r_wb.cause <= take_exc ? exc_cause : intr_cause;
        if (take_exc) r_wb.next_pc <= trap_target;
        if (do_mret)  r_wb.next_pc <= mepc;
        if (mm.reg_we && !take_trap) begin
            r_wb.rd      <= mm.rd;
            r_wb.rd_data <= wb_d;
        end
        if (load) begin
            r_wb.mem_addr  <= mm_result;
            r_wb.mem_rmask <= size;
            r_wb.mem_rdata <= (dmem_rdata >> {mm_result[1:0], 3'b000}) & size_bits;
        end
        if (store) begin
            r_wb.mem_addr  <= mm_result;
            r_wb.mem_wmask <= size;
            r_wb.mem_wdata <= mm_store & size_bits;
        end
    end
endmodule
