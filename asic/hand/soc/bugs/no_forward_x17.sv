// 检查：forward
// 放进去的错误：x17 从 WB 段转发的那一路没有接上，改去读寄存器堆。写和读在同一个周期里碰上，时序约束说那条路不用管。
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
// 第二轮：触发器比逻辑门贵得多（一位 20 µm²，还要时钟），能从别处算出来的就不存：
//   ⑨ 寄存器堆挪到 EX 段去读，地址用 EX 里的机器码：ex_r1、ex_r2 六十四位不要了。隔三条的那一条，这时早已写进去
//   ⑩ 立即数、ALU 的操作和各种选择，在 EX 段从机器码现译，不在 ID 段译好了再存
//   ⑪ IF/ID 里那条指令的地址永远是 pc − 4，不存
//   ⑫ 异常的编号只有四种，存两位；没对齐的跳转就是其中一种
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
    // EX 段要用、又不方便从机器码现译的几个控制信号
    typedef struct packed {
        logic       reg_we;                             // 要写，而且不是写 x0
        logic       halt, mret, exc;
        logic [1:0] code;                               // 哪一种异常：0 跳转没对齐，1 ecall，2 非法指令，3 ebreak
    } ex_t;

    // MEM 段还要用的
    typedef struct packed {
        logic       reg_we, mem_re, mem_we, halt, csr, mret, exc;
        logic [1:0] code;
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
    gated_reg #(32) u_ifid (.clk, .en (!stall), .d (imem_rdata), .q (insn));
    assign ifid_pc = pc - 30'd1;                        // 这条指令有效的时候，PC 一定刚好比它多走了一步
    always_ff @(posedge clk) ifid_v <= !rst && !kill && (stall ? ifid_v : !stopped);

    // ───────────────────────── ID ─────────────────────────
    /* verilator lint_off UNUSEDSIGNAL */
    rv_pkg::ctrl_t dec;                                 // 这里只要：合不合法、写不写、读不读、停不停
    logic [31:0]   dec_imm;
    /* verilator lint_on UNUSEDSIGNAL */
    logic [4:0]    id_rs1, id_rs2, id_rd;
    decoder u_dec (.insn, .ctrl (dec), .imm (dec_imm));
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
        id.reg_we = (is_csr || (plain && dec.reg_we)) && id_rd != 5'd0;
        id.halt   = plain && dec.halt;
        id.mret   = is_mret;
        id.exc    = id_exc;
        id.code   = {!is_ecall, is_ecall || !dec.illegal};
    end

    logic        wb_we;
    logic [4:0]  memwb_rd;
    logic [31:0] wb_data;
    logic [31:0] ex_insn, rf1, rf2;
    regfile #(.BYPASS (1'b1)) u_regs (
        .clk, .we (memwb_v && wb_we), .waddr (memwb_rd), .wdata (wb_data),
        .raddr1 (ex_insn[19:15]), .rdata1 (rf1), .raddr2 (ex_insn[24:20]), .rdata2 (rf2)
    );

    // 这条指令和前面两条撞上了没有。它进 EX 的时候，那两条正好在 MEM 和 WB：选哪一路现在就能定
    ex_t         ex;
    mem_t        mm;
    logic        ex_slow;                               // EX 里的是 load 或 CSR 指令：结果到 MEM 段末尾才有
    logic        hit1_ex, hit2_ex, hit1_mm, hit2_mm;
    assign hit1_ex = idex_v  && ex.reg_we && ex_insn[11:7] == id_rs1;
    assign hit2_ex = idex_v  && ex.reg_we && ex_insn[11:7] == id_rs2;
    assign hit1_mm = exmem_v && mm.reg_we && mm.rd == id_rs1;
    assign hit2_mm = exmem_v && mm.reg_we && mm.rd == id_rs2;
    // 写寄存器的几种指令里，只有 load（00000）和 SYSTEM（11100）的第 6、4 位相同
    assign ex_slow = ex_insn[6] == ex_insn[4];
    assign stall   = ifid_v && ex_slow && ((uses_rs1 && hit1_ex) || (uses_rs2 && hit2_ex));

    logic [31:2] ex_pc;
    logic        f1_mem, f1_wb, f1_reg, f2_mem, f2_wb, f2_reg;
    gated_reg #(30) u_ex_pc (.clk, .en (ifid_v), .d (ifid_pc), .q (ex_pc));
    gated_reg #(32) u_ex_in (.clk, .en (ifid_v), .d (insn),    .q (ex_insn));
    gated_reg #($bits(ex) + 6) u_ex_c (
        .clk, .en (ifid_v), .q ({ex, f1_mem, f1_wb, f1_reg, f2_mem, f2_wb, f2_reg}),
        .d ({id, hit1_ex, hit1_mm && !hit1_ex && id_rs1 != 5'd17, !hit1_ex && !(hit1_mm && id_rs1 != 5'd17),
                 hit2_ex, hit2_mm && !hit2_ex, !hit2_ex && !hit2_mm})
    );
    always_ff @(posedge clk) idex_v <= ifid_v && !rst && !kill && !stall;

    // ───────────────────────── EX ─────────────────────────
    // 现译。到这里的指令，要么 opcode 合法，要么 exc = 1（那时数据通路上是什么都无所谓）。
    // 所以只要在合法的十一种里分得开就行，每一项都比完整的译码短：o = 机器码的 6 – 2 位
    //     OP 01100   OP-IMM 00100   LOAD 00000   STORE 01000   BRANCH 11000   JAL 11011
    //     JALR 11001   LUI 01101   AUIPC 00101   SYSTEM 11100   FENCE 00011
    logic [4:0]  o;
    logic [2:0]  f3;
    logic        ex_load, ex_store_v, ex_branch, ex_jump, ex_csr;
    logic        t_u, t_j, t_b, t_s, t_i, a_pc, a_rs1, b_rs2, is_alu;
    logic [31:0] ex_imm;
    logic [3:0]  alu_op;
    assign o          = ex_insn[6:2];
    assign f3         = ex_insn[14:12];
    assign ex_load    = !ex.exc && o == 5'b00000;
    assign ex_store_v = !ex.exc && o == 5'b01000;
    assign ex_branch  = !ex.exc && o[4] && !o[2] && !o[0];
    assign ex_jump    = !ex.exc && o[4] && !o[2] && o[0];
    assign ex_csr     = !ex.exc && o[4] && o[2] && f3[1:0] != 2'b00;

    assign t_u    = o[2] && o[0];                       // 五种立即数
    assign t_j    = o[1];
    assign t_b    = o[4] && !o[0];
    assign t_s    = !o[4] && o[3] && !o[2];
    assign t_i    = !(t_u || t_j || t_b || t_s);
    assign ex_imm[31]    = ex_insn[31];
    assign ex_imm[30:20] = t_u ? ex_insn[30:20] : {11{ex_insn[31]}};
    assign ex_imm[19:12] = (t_u || t_j) ? ex_insn[19:12] : {8{ex_insn[31]}};
    assign ex_imm[11]    = ((t_i || t_s) && ex_insn[31]) || (t_b && ex_insn[7]) || (t_j && ex_insn[20]);
    assign ex_imm[10:5]  = ex_insn[30:25] & {6{!t_u}};
    assign ex_imm[4:1]   = ({4{t_i || t_j}} & ex_insn[24:21]) | ({4{t_s || t_b}} & ex_insn[11:8]);
    assign ex_imm[0]     = (t_i && ex_insn[20]) || (t_s && ex_insn[7]);

    assign a_pc   = o[1] || (o[4] && !o[0]) || (t_u && !o[3]);
    assign a_rs1  = !(o[1] || (o[4] && !o[0]) || t_u);  // LUI 两个都不选，a 就是 0
    assign b_rs2  = o[3] && o[2] && !o[0];
    assign is_alu = o[2] && !o[0];
    assign alu_op = {ex_insn[30] && is_alu && (o[3] || f3 == 3'b101), f3 & {3{is_alu}}};

    logic [31:0] mm_result, rs1, rs2, alu_a, alu_b;
    assign rs1   = ({32{f1_mem}} & mm_result) | ({32{f1_wb}} & wb_data) | ({32{f1_reg}} & rf1);
    assign rs2   = ({32{f2_mem}} & mm_result) | ({32{f2_wb}} & wb_data) | ({32{f2_reg}} & rf2);
    assign alu_a = ({32{a_rs1}} & rs1) | ({32{a_pc}} & {ex_pc, 2'b00});
    assign alu_b = b_rs2 ? rs2 : ex_imm;
    alu u_alu (.a (alu_a), .b (alu_b), .op (alu_pkg::alu_op_t'(alu_op)), .y (alu_y));

    // 有符号的比较：两边的符号位都取反，就变成无符号的了。所以一条进位链够三种比较用
    logic       flip, lt, eq, cond, mis_pc;
    assign flip     = !f3[1];
    assign lt       = {rs1[31] ^ flip, rs1[30:0]} < {rs2[31] ^ flip, rs2[30:0]};
    assign eq       = rs1 == rs2;
    assign cond     = (f3[2] ? lt : eq) ^ f3[0];
    assign redirect = idex_v && (ex_jump || (ex_branch && cond));
    assign mis_pc   = redirect && alu_y[1];
    assign ex_stop  = idex_v && ex.halt && !flush_all;
    always_ff @(posedge clk) stopped <= !rst && (stopped || ex_stop);

    // 送进 EX/MEM 的两格数据。结果：CSR 指令是要写进去的数；jal / jalr 是返回地址，
    // 可是目标没对齐的时候返回地址没有人要，改放目标，好记进 mtval
    logic [31:0] ex_result, ex_store, mm_store;
    logic        r_link;
    assign r_link    = ex_jump && !alu_y[1];
    assign ex_result = ex_csr ? (f3[2] ? {27'b0, ex_insn[19:15]} : rs1)
                              : r_link ? {ifid_pc, 2'b00} : alu_y;
    assign ex_store  = (ex_csr || ex.exc) ? ex_insn : rs2;          // 这两类指令不存数，格子空着，给机器码用

    mem_t ex_m;
    always_comb begin
        ex_m.reg_we = ex.reg_we;
        ex_m.mem_re = ex_load;
        ex_m.mem_we = ex_store_v;
        ex_m.halt   = ex.halt;
        ex_m.csr    = ex_csr;
        ex_m.mret   = ex.mret;
        ex_m.exc    = ex.exc || mis_pc;
        ex_m.code   = ex.code & {2{ex.exc}};            // 没对齐的跳转本身不是异常指令，编号自然是 0
        ex_m.funct3 = f3;
        ex_m.rd     = ex_insn[11:7];
    end
    logic [31:2] mm_pc;
    gated_reg #(32) u_mm_res (.clk, .en (idex_v), .d (ex_result), .q (mm_result));
    gated_reg #(32) u_mm_st  (.clk, .en (idex_v), .d (ex_store),  .q (mm_store));
    gated_reg #(30) u_mm_pc  (.clk, .en (idex_v), .d (ex_pc),     .q (mm_pc));
    gated_reg #($bits(mm)) u_mm_c (.clk, .en (idex_v), .d (ex_m), .q (mm));
    always_ff @(posedge clk) exmem_v <= idex_v && !rst && !flush_all;

    // ───────────────────────── MEM ─────────────────────────
    logic        mis_mem, mm_mis_pc, mm_ill, csr_wen, csr_bad, irq_pending, take_irq, take_exc, exc, bad_insn, load, store;
    logic [31:0] csr_rdata, irq_cause, exc_cause, exc_tval, trap_cause, load_data, wb_d;
    assign mis_mem   = (mm.mem_re || mm.mem_we)
                       && ((mm.funct3[0] && mm_result[0]) || (mm.funct3[1] && mm_result[1:0] != 2'b00));
    assign bad_insn  = mm.csr && csr_bad;
    assign mm_mis_pc = mm.exc && mm.code == 2'd0;
    assign mm_ill    = mm.exc && mm.code == 2'd2;
    assign csr_wen   = mm.funct3[1:0] == 2'b01 || mm_store[19:15] != 5'd0;      // CSR 指令的机器码在存数那一格里
    assign exc       = mm.exc || mis_mem || bad_insn;
    assign exc_cause = mis_mem ? (mm.mem_we ? 32'd6 : 32'd4) : bad_insn ? 32'd2
                       : {28'b0, mm.code == 2'd1, 1'b0, mm.code != 2'd0, mm.code[0]};      // 1 → 11，2 → 2，3 → 3
    // mtval：没对齐的地址或目标在结果那一格，非法指令的机器码在存数那一格，其余的异常是 0
    assign exc_tval  = ({32{mis_mem || mm_mis_pc}} & {mm_result[31:1], mm_result[0] && mis_mem})
                       | ({32{!mis_mem && (bad_insn || mm_ill)}} & mm_store);

    assign take_irq   = exmem_v && irq_pending && !mm.halt;
    assign take_exc   = exmem_v && exc && !take_irq;
    assign take_trap  = exmem_v && ((irq_pending && !mm.halt) || exc);
    assign do_mret    = exmem_v && mm.mret && !take_irq;
    assign flush_all  = take_trap || do_mret;
    assign trap_cause = take_irq ? irq_cause : exc_cause;

    csr u_csr (
        .clk, .rst,
        .addr (mm_store[31:20]), .op (mm.funct3[1:0]), .wen (csr_wen), .src (mm_result),
        .commit (exmem_v && mm.csr && !take_trap), .rdata (csr_rdata), .bad (csr_bad),
        .trap (take_trap), .trap_pc ({mm_pc, 2'b00}), .trap_cause, .trap_tval (exc_tval & {32{!take_irq}}),
        .mret (do_mret), .trap_target, .mepc,
        .irq_software, .irq_timer, .irq_external, .irq_pending, .irq_cause,
        .retired (exmem_v && !take_trap), .mtime
    );

    // load、store 只会因为中断、没对齐而作废：它们不是 CSR 指令，也不带 ID、EX 段来的异常（下面有断言）。
    // 直接用 take_trap 也对，可是那样“CSR 编号合不合法”就串进了 dmem_re 这条最紧的输出，慢 3 ns
    logic mem_ok;
    assign mem_ok = exmem_v && !irq_pending && !mis_mem;
    assign load   = mem_ok && mm.mem_re;
    assign store  = mem_ok && mm.mem_we;
    lsu u_lsu (
        .offset (mm_result[1:0]), .funct3 (mm.funct3), .we (store), .store_data (mm_store),
        .wstrb (dmem_wstrb), .wdata (dmem_wdata), .rdata (dmem_rdata), .load_data
    );
    assign dmem_addr = {mm_result[31:2], 2'b00};
    assign dmem_re   = load;
    assign wb_d      = mm.csr ? csr_rdata : mm.mem_re ? load_data : mm_result;

    logic wb_halt;
    gated_reg #(32) u_wb_d (.clk, .en (exmem_v), .d (wb_d), .q (wb_data));
    gated_reg #(7)  u_wb_c (.clk, .en (exmem_v), .d ({mm.reg_we && !take_trap, mm.halt, mm.rd}), .q ({wb_we, wb_halt, memwb_rd}));
    always_ff @(posedge clk) memwb_v <= exmem_v && !take_irq && !rst;

    assign halt    = memwb_v && wb_halt;
    assign illegal = 1'b0;                              // 非法指令一律引发异常，从来不会走到这里
    assign kill    = redirect || ex_stop || flush_all;

`ifdef FORMAL
    // EX 段的指令要用读口的值时，WB 段这个周期正在写的，一定是别的寄存器。
    // 所以“写进去、马上又从读口出来”那条路没有人走，时序上不用管它（verify.py forward）
    // 从任意一个状态出发，走过一两个时钟沿以后就成立，所以不用管它是怎么复位的
    logic seen = 1'b0, twice = 1'b0;
    always_ff @(posedge clk) {twice, seen} <= {seen, 1'b1};
    // IF/ID 里没有存 PC。照着存一份，只给证明用：指令有效的时候，它一定等于“现在的 PC 减 4”
    logic [31:2] kept_pc;
    logic        kept = 1'b0;                           // 至少存过一次；在那以前，两边都是任意的数
    always_ff @(posedge clk) if (!stall) {kept, kept_pc} <= {1'b1, pc};
    always_ff @(posedge clk) if (kept && ifid_v) assert (ifid_pc == kept_pc);
    // MEM 段的 load、store 不会同时是别的种类
    always_ff @(posedge clk) if (twice && exmem_v && (mm.mem_re || mm.mem_we))
        assert (!mm.csr && !mm.exc && !mm.halt && !mm.mret);
    always_ff @(posedge clk) if (seen && idex_v && memwb_v && wb_we) begin
        assert (!(f1_reg && ex_insn[19:15] == memwb_rd));
        assert (!(f2_reg && ex_insn[24:20] == memwb_rd));
    end
`endif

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
