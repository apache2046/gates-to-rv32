// core_trap.sv 的一个改法：再把 ALU 的操作数在 ID 段先选一半。由 asic/sta/variants.py 生成，改了哪几行看 make diff-flat
// 五级流水的 RV32I 处理器，再加上 CSR、异常和中断：core_pipe.sv 的全部内容都在，新增和改动的地方标着【trap】。
//
// trap 的规矩只有一条：所有的异常和中断，都等指令走到 MEM 段才处理。
// 这时比它老的指令都已经过了会出事的地方，比它年轻的（IF、ID、EX 里的三条）还什么都没有改，一笔勾销就行。
//
// 四个开关分别打开对付 hazard 的手段。全关时是一条“朴素”的流水线，只有互不相关的指令能跑对；
// 全开才是完整的处理器：
//   FORWARD  forwarding（前递）：要用的值还没写回寄存器堆时，直接从后面的级间寄存器里拿
//   STALL    stall（停顿）：取数指令的下一条就要用它的结果时，让后一条等一个周期
//   FLUSH    flush（冲刷）：分支成立或跳转时，作废已经取进来的后两条指令
//   BYPASS   寄存器堆在同一个周期里“先写后读”。不单独设置时跟着 FORWARD 走
module core_trap #(
    parameter logic [31:0] RESET_PC = 32'h0000_0000,     // 复位之后从哪个地址开始取指
    parameter bit          FORWARD  = 1'b1,
    parameter bit          STALL    = 1'b1,
    parameter bit          FLUSH    = 1'b1,
    parameter bit          BYPASS   = FORWARD,
    // 【trap】1：ebreak 停机（小地图的约定）；0：引发断点异常
    parameter bit          EBREAK_HALTS = 1'b1
) (
    input  logic        clk,
    input  logic        rst,
    // 取指口
    output logic [31:0] imem_addr,
    input  logic [31:0] imem_rdata,
    // 访存口
    output logic [31:0] dmem_addr,
    output logic        dmem_re,       // 这个周期要读
    output logic [31:0] dmem_wdata,
    output logic [3:0]  dmem_wstrb,    // 这个周期要写哪几个字节，全 0 就是不写
    input  logic [31:0] dmem_rdata,
    // 【trap】三根中断线：一直保持到 handler 把原因撤掉。必须和 clk 同步，芯片外面来的先过同步器。
    // mtime 是定时器此刻的时间，只给 CSR time 读
    input  logic        irq_software,
    input  logic        irq_timer,
    input  logic        irq_external,
    input  logic [63:0] mtime,
    // 状态
    output logic        halt,          // ebreak 走到了 WB
    output logic        illegal,       // 不认识的指令走到了 WB
    // 退休口：走完 WB 的那条指令读了什么、写了什么（只给测试台看）
    output rv_pkg::retire_t ret
);
    // ───────────────────────── 四组级间寄存器 ─────────────────────────
    // 每一组都带着 valid：为 0 表示这一段现在是个 bubble（气泡），里面没有指令。
    // bubble 的每一位都是 0，所以它什么也不会做
    typedef struct packed {
        logic            valid;
        logic [31:0]     pc;
        logic [31:0]     insn;
    } if_id_t;

    // 【trap】SYSTEM 指令和异常的信息：和控制信号一样，跟着指令往后走
    typedef struct packed {
        logic            csr;         // 是一条 CSR 指令
        logic            csr_wen;     // 而且要写（csrrs / csrrc 的源是 x0 时只读）
        logic            mret;
        logic            exc;         // 已经发现异常，先记着
        logic [3:0]      cause;       // 异常的编号
    } sys_t;

    typedef struct packed {
        logic            valid;
        logic [31:0]     pc;
        rv_pkg::ctrl_t   ctrl;        // 译码器给出的控制信号，跟着指令一起往后走
        logic [4:0]      rd;          // 三个寄存器的编号和 funct3：EX 要用，或者要接着往后带
        logic [4:0]      rs1;
        logic [4:0]      rs2;
        logic [2:0]      funct3;
        logic [31:0]     imm;
        logic [31:0]     rs1_data;    // 在 ID 段从寄存器堆读到的值，可能已经过时
        logic [31:0]     rs2_data;
        logic [31:0]     insn;        // 【trap】CSR 的编号和非法指令的 mtval 从这里取
        sys_t            sys;         // 【trap】
    } id_ex_t;

    typedef struct packed {
        logic            valid;
        rv_pkg::ctrl_t   ctrl;
        logic [4:0]      rd;
        logic [2:0]      funct3;      // 访存的宽度和符号
        logic [31:0]     result;      // 运算结果或访存地址；对 jal / jalr 是返回地址 pc + 4
        logic [31:0]     store_data;  // 存数指令要写出去的值
        logic [31:0]     pc;          // 【trap】要记进 mepc
        logic [11:0]     csr_addr;    // 【trap】
        logic [31:0]     tval;        // 【trap】要记进 mtval 的值
        sys_t            sys;         // 【trap】
        rv_pkg::retire_t ret;         // 退休记录，边走边填；同样只为验证服务
    } ex_mem_t;

    typedef struct packed {
        logic            valid;
        rv_pkg::ctrl_t   ctrl;
        logic [4:0]      rd;
        logic [31:0]     wb_data;     // 要写进寄存器堆的值
        rv_pkg::retire_t ret;
    } mem_wb_t;

    if_id_t  if_id;
    id_ex_t  id_ex;
    ex_mem_t ex_mem;
    mem_wb_t mem_wb;

    // 对付 hazard 用到的信号，怎样算出来的在文件末尾
    logic        stall;               // ID 段的指令要等一个周期：PC、IF/ID 不动，往 EX 送一个 bubble
    logic        kill;                // 作废 IF、ID 两段里的指令
    logic        redirect;            // EX 段决定改变 PC
    logic [31:0] target;              // 改到哪里

    // 【trap】MEM 段的决定，也在后面定义
    logic        take_irq;            // 响应中断：MEM 段的这条指令这次不执行，回来以后再说
    logic        take_exc;            // MEM 段的这条指令引发异常
    logic        take_trap;           // 以上两者之一：去 handler
    logic        do_mret;             // MEM 段是 mret：回到 mepc
    logic        flush_all;           // 作废 IF、ID、EX 三段里的指令
    logic [31:0] trap_target, mepc;

    // ───────────────────────── IF：取指 ─────────────────────────
    logic [31:0] pc;
    logic        stopped;             // 已经遇到 ebreak 或不认识的指令：不再取新的

    always_ff @(posedge clk) begin
        if (rst)                      pc <= RESET_PC;
        else if (take_trap)           pc <= trap_target;  // 【trap】MEM 段的指令比 EX 段的老，它说了算
        else if (do_mret)             pc <= mepc;         // 【trap】
        else if (redirect)            pc <= target;
        else if (!stall && !stopped)  pc <= pc + 32'd4;
    end
    assign imem_addr = pc;

    always_ff @(posedge clk) begin
        if (rst || kill) begin
            if_id <= '0;                                  // bubble
        end else if (!stall) begin
            if_id.valid <= !stopped;
            if_id.pc    <= pc;
            if_id.insn  <= imem_rdata;
        end
    end

    // ───────────────────────── ID：译码、读寄存器 ─────────────────────────
    rv_pkg::ctrl_t dec_ctrl, id_ctrl;
    logic [31:0]   id_imm, id_rs1_data, id_rs2_data;
    logic [4:0]    id_rs1, id_rs2;

    decoder u_dec (.insn (if_id.insn), .ctrl (dec_ctrl), .imm (id_imm));

    assign id_rs1 = if_id.insn[19:15];
    assign id_rs2 = if_id.insn[24:20];

    // 【trap】译码器只认得 ebreak，别的 SYSTEM 指令它一律报“非法”。在这里把它们认出来，顺便整理出异常信息
    logic is_csr, is_ecall, is_mret, is_wfi;
    sys_t id_sys;
    assign is_csr   = (if_id.insn[6:0] == rv_pkg::OP_SYSTEM) && if_id.insn[13:12] != 2'b00;
    assign is_ecall = (if_id.insn == 32'h0000_0073);
    assign is_mret  = (if_id.insn == 32'h3020_0073);
    assign is_wfi   = (if_id.insn == 32'h1050_0073);

    always_comb begin
        id_ctrl = dec_ctrl;
        id_sys  = '0;
        if (is_csr) begin
            id_ctrl          = '0;
            id_ctrl.reg_we   = 1'b1;                      // rd = CSR 的旧值
            id_ctrl.uses_rs1 = !if_id.insn[14];           // 带 i 的三条：那 5 位是立即数，不是寄存器编号
            id_sys.csr       = 1'b1;
            id_sys.csr_wen   = (if_id.insn[13:12] == 2'b01) || id_rs1 != 5'd0;
        end else if (is_mret) begin
            id_ctrl          = '0;
            id_sys.mret      = 1'b1;
        end else if (is_wfi) begin
            id_ctrl          = '0;                        // wfi：当作空操作
        end else if (is_ecall || dec_ctrl.illegal || (dec_ctrl.halt && !EBREAK_HALTS)) begin
            id_ctrl          = '0;                        // 有异常的指令什么也不许做，只把原因带走
            id_sys.exc       = 1'b1;
            id_sys.cause     = is_ecall ? 4'd11 : dec_ctrl.illegal ? 4'd2 : 4'd3;
        end
    end

    // 注意写口：接的是 WB 段，也就是三个周期之前从 ID 走过去的那条指令
    regfile #(.BYPASS (BYPASS)) u_regs (
        .clk,
        .we     (mem_wb.valid && mem_wb.ctrl.reg_we),
        .waddr  (mem_wb.rd),
        .wdata  (mem_wb.wb_data),
        .raddr1 (id_rs1), .rdata1 (id_rs1_data),
        .raddr2 (id_rs2), .rdata2 (id_rs2_data)
    );

    always_ff @(posedge clk) begin
        if (rst || kill || stall || !if_id.valid) begin
            id_ex <= '0;                                  // bubble
        end else begin
            id_ex.valid    <= 1'b1;
            id_ex.pc       <= if_id.pc;
            id_ex.ctrl     <= id_ctrl;
            id_ex.rd       <= if_id.insn[11:7];
            id_ex.rs1      <= id_rs1;
            id_ex.rs2      <= id_rs2;
            id_ex.funct3   <= if_id.insn[14:12];
            id_ex.imm      <= id_imm;
            id_ex.rs1_data <= id_rs1_data;
            id_ex.rs2_data <= id_rs2_data;
            id_ex.insn     <= if_id.insn;
            id_ex.sys      <= id_sys;                     // 【trap】
        end
    end

    // ───────────────────────── EX：执行 ─────────────────────────
    logic [31:0] ex_rs1_data, ex_rs2_data;     // 真正用的操作数：该 forwarding 的已经换成新值
    logic [31:0] alu_a, alu_b, alu_y, ex_pc4;

    assign ex_pc4 = id_ex.pc + 32'd4;

    // forwarding：离得最近的那条最新，所以 MEM 段优先于 WB 段
    logic fwd1_mem, fwd1_wb, fwd2_mem, fwd2_wb;
    // 提前一个周期算：现在在 EX 段的（id_ex），下个周期到 MEM 段；在 MEM 段的（ex_mem），到 WB 段
    logic [3:0] soon, fwd_q;
    assign soon[3] = id_ex.valid && id_ex.ctrl.reg_we && id_ex.rd != 5'd0 && id_ex.rd == id_rs1;
    assign soon[2] = ex_mem.valid && ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0 && ex_mem.rd == id_rs1;
    assign soon[1] = id_ex.valid && id_ex.ctrl.reg_we && id_ex.rd != 5'd0 && id_ex.rd == id_rs2;
    assign soon[0] = ex_mem.valid && ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0 && ex_mem.rd == id_rs2;
    always_ff @(posedge clk) begin
        if (rst || kill || stall || !if_id.valid) fwd_q <= 4'b0000;      // 和 id_ex 一起变成 bubble
        else                                      fwd_q <= soon;
    end
    assign {fwd1_mem, fwd1_wb, fwd2_mem, fwd2_wb} = FORWARD ? fwd_q : 4'b0000;
`ifdef FORMAL
    // 证明时多查一条：提前算好的，每个周期都和现算的一样
    logic [3:0] now;
    assign now[3] = ex_mem.valid && ex_mem.ctrl.reg_we
                      && ex_mem.rd != 5'd0 && ex_mem.rd == id_ex.rs1;
    assign now[2] = mem_wb.valid && mem_wb.ctrl.reg_we
                      && mem_wb.rd != 5'd0 && mem_wb.rd == id_ex.rs1;
    assign now[1] = ex_mem.valid && ex_mem.ctrl.reg_we
                      && ex_mem.rd != 5'd0 && ex_mem.rd == id_ex.rs2;
    assign now[0] = mem_wb.valid && mem_wb.ctrl.reg_we
                      && mem_wb.rd != 5'd0 && mem_wb.rd == id_ex.rs2;
    initial assume (rst);
    always @(posedge clk) if (!rst) a_same: assert (fwd_q == now);
`endif

    assign ex_rs1_data = fwd1_mem ? ex_mem.result : fwd1_wb ? mem_wb.wb_data : id_ex.rs1_data;
    assign ex_rs2_data = fwd2_mem ? ex_mem.result : fwd2_wb ? mem_wb.wb_data : id_ex.rs2_data;

    // ALU 的操作数：用不用 pc 和立即数，译码时就知道，在 ID 段先选好；EX 段只剩“换不换成 forwarding 来的”
    logic [31:0] a_base, b_base;
    logic [1:0]  a_fwd, b_fwd;                            // {从 MEM 段来, 从 WB 段来}
    always_ff @(posedge clk) begin
        if (rst || kill || stall || !if_id.valid) begin
            {a_base, b_base, a_fwd, b_fwd} <= '0;
        end else begin
            a_base <= (id_ctrl.a_sel == rv_pkg::A_PC)   ? if_id.pc :
                      (id_ctrl.a_sel == rv_pkg::A_ZERO) ? 32'd0    : id_rs1_data;
            b_base <= (id_ctrl.b_sel == rv_pkg::B_IMM)  ? id_imm   : id_rs2_data;
            a_fwd  <= (id_ctrl.a_sel == rv_pkg::A_RS1 && FORWARD) ? soon[3:2] : 2'b00;
            b_fwd  <= (id_ctrl.b_sel == rv_pkg::B_RS2 && FORWARD) ? soon[1:0] : 2'b00;
        end
    end
    assign alu_a = a_fwd[1] ? ex_mem.result : a_fwd[0] ? mem_wb.wb_data : a_base;
    assign alu_b = b_fwd[1] ? ex_mem.result : b_fwd[0] ? mem_wb.wb_data : b_base;
`ifdef FORMAL
    logic [31:0] a_now, b_now;
    assign a_now = (id_ex.ctrl.a_sel == rv_pkg::A_PC)   ? id_ex.pc  :
                   (id_ex.ctrl.a_sel == rv_pkg::A_ZERO) ? 32'd0     : ex_rs1_data;
    assign b_now = (id_ex.ctrl.b_sel == rv_pkg::B_IMM)  ? id_ex.imm : ex_rs2_data;
    always @(posedge clk) if (!rst) a_ops: assert (alu_a == a_now && alu_b == b_now);
`endif

    alu u_alu (
        .a (alu_a), .b (alu_b), .op (alu_pkg::alu_op_t'(id_ex.ctrl.alu_op)), .y (alu_y)
    );

    // 分支比较器：ALU 正忙着算跳转目标，比较另用一组电路
    logic eq, lt, ltu, cond, ex_stop;
    assign eq  = (ex_rs1_data == ex_rs2_data);
    assign lt  = ($signed(ex_rs1_data) < $signed(ex_rs2_data));
    assign ltu = (ex_rs1_data < ex_rs2_data);

    always_comb begin
        case (id_ex.funct3)
            3'b000:  cond = eq;          // beq
            3'b001:  cond = !eq;         // bne
            3'b100:  cond = lt;          // blt
            3'b101:  cond = !lt;         // bge
            3'b110:  cond = ltu;         // bltu
            default: cond = !ltu;        // bgeu
        endcase
    end

    // 分支和跳转到 EX 才见分晓：这时后面已经跟进来两条指令了
    assign redirect = id_ex.valid && (id_ex.ctrl.jump || (id_ex.ctrl.branch && cond));
    assign target   = {alu_y[31:1], alu_y[0] && !id_ex.ctrl.jalr};
    assign ex_stop  = id_ex.valid && (id_ex.ctrl.halt || id_ex.ctrl.illegal)
                      && !flush_all;                      // 【trap】要被作废的 ebreak 不算数

    // 【trap】到 EX 才看得出来的异常：跳转的目标不是 4 的倍数
    logic        mis_pc;
    logic [31:0] ex_tval;
    sys_t        ex_sys;
    assign mis_pc = redirect && target[1];
    always_comb begin
        ex_sys  = id_ex.sys;
        // 非法指令要留下它自己的机器码。CSR 指令也带着：万一没有这个 CSR，它也是非法指令
        ex_tval = (id_ex.sys.csr || id_ex.sys.cause == 4'd2) ? id_ex.insn : 32'd0;
        if (mis_pc) begin
            ex_sys.exc   = 1'b1;
            ex_sys.cause = 4'd0;
            ex_tval      = target;
        end
    end

    always_ff @(posedge clk) begin
        if (rst)          stopped <= 1'b0;
        else if (ex_stop) stopped <= 1'b1;
    end

    always_ff @(posedge clk) begin
        if (rst || flush_all) begin
            ex_mem <= '0;                                 // 【trap】EX 段的指令也作废
        end else begin
            ex_mem.valid      <= id_ex.valid;
            ex_mem.ctrl       <= id_ex.ctrl;
            ex_mem.rd         <= id_ex.rd;
            ex_mem.funct3     <= id_ex.funct3;
            ex_mem.result     <= id_ex.sys.csr        // 【trap】对 CSR 指令是要写进去的操作数
                                 ? (id_ex.funct3[2] ? {27'b0, id_ex.rs1} : ex_rs1_data)
                                 : (id_ex.ctrl.wb_sel == rv_pkg::WB_PC4) ? ex_pc4 : alu_y;
            ex_mem.store_data <= ex_rs2_data;
            ex_mem.pc         <= id_ex.pc;                // 【trap】这四行
            ex_mem.csr_addr   <= id_ex.insn[31:20];
            ex_mem.tval       <= ex_tval;
            ex_mem.sys        <= ex_sys;
            // 退休记录的前一半：到 EX 才知道读到了什么、下一条去哪里
            ex_mem.ret          <= '0;
            ex_mem.ret.pc       <= id_ex.pc;
            ex_mem.ret.insn     <= id_ex.insn;
            ex_mem.ret.next_pc  <= ex_stop ? id_ex.pc : redirect ? target : ex_pc4;
            ex_mem.ret.rs1      <= id_ex.ctrl.uses_rs1 ? id_ex.rs1 : 5'd0;
            ex_mem.ret.rs1_data <= id_ex.ctrl.uses_rs1 ? ex_rs1_data : 32'd0;
            ex_mem.ret.rs2      <= id_ex.ctrl.uses_rs2 ? id_ex.rs2 : 5'd0;
            ex_mem.ret.rs2_data <= id_ex.ctrl.uses_rs2 ? ex_rs2_data : 32'd0;
        end
    end

    // ───────────────────────── MEM：访存 ─────────────────────────
    logic [31:0] load_data, mem_wb_data, size_bits;
    logic [3:0]  size;                         // 访存的宽度：1、2 或 4 个字节
    logic        mem_load, mem_store;

    // 【trap】要进 trap 的这个周期，不许碰存储器
    assign mem_load  = ex_mem.valid && ex_mem.ctrl.mem_re && !take_trap;
    assign mem_store = ex_mem.valid && ex_mem.ctrl.mem_we && !take_trap;

    // ───────────────────────── 【trap】在 MEM 段做决定 ─────────────────────────
    logic        mis_mem, csr_bad, exc, irq_pending;
    logic [31:0] csr_rdata, exc_cause, exc_tval, irq_cause, trap_cause;

    // 访存地址没对齐：半字的地址要是 2 的倍数，字的地址要是 4 的倍数
    assign mis_mem = (ex_mem.ctrl.mem_re || ex_mem.ctrl.mem_we)
                     && ((ex_mem.funct3[1:0] == 2'b01 && ex_mem.result[0])
                         || (ex_mem.funct3[1:0] == 2'b10 && ex_mem.result[1:0] != 2'b00));

    always_comb begin
        exc       = ex_mem.sys.exc;                       // 前面几段带过来的
        exc_cause = {28'b0, ex_mem.sys.cause};
        exc_tval  = ex_mem.tval;
        if (mis_mem) begin                                // 到 MEM 才看得出来的两种
            exc       = 1'b1;
            exc_cause = ex_mem.ctrl.mem_we ? 32'd6 : 32'd4;
            exc_tval  = ex_mem.result;
        end else if (ex_mem.sys.csr && csr_bad) begin
            exc       = 1'b1;
            exc_cause = 32'd2;
        end
    end

    assign take_irq   = ex_mem.valid && irq_pending && !ex_mem.ctrl.halt;   // 中断优先
    assign take_exc   = ex_mem.valid && exc && !take_irq;
    assign take_trap  = take_irq || take_exc;
    assign do_mret    = ex_mem.valid && ex_mem.sys.mret && !take_irq;
    assign flush_all  = take_trap || do_mret;
    assign trap_cause = take_irq ? irq_cause : exc_cause;

    csr u_csr (
        .clk, .rst,
        .addr       (ex_mem.csr_addr),
        .op         (ex_mem.funct3[1:0]),
        .wen        (ex_mem.sys.csr_wen),
        .src        (ex_mem.result),
        .commit     (ex_mem.valid && ex_mem.sys.csr && !take_trap),
        .rdata      (csr_rdata),
        .bad        (csr_bad),
        .trap       (take_trap),
        .trap_pc    (ex_mem.pc),
        .trap_cause,
        .trap_tval  (take_irq ? 32'd0 : exc_tval),
        .mret       (do_mret),
        .trap_target, .mepc,
        .irq_software, .irq_timer, .irq_external, .irq_pending, .irq_cause,
        .retired    (ex_mem.valid && !take_trap),
        .mtime
    );

    // 中断入口的记号：下一条走过 MEM 的指令就是 handler 的第一条（只为验证服务）。0 表示没有
    logic [31:0] intr_cause;
    always_ff @(posedge clk) begin
        if (rst)               intr_cause <= 32'd0;
        else if (take_irq)     intr_cause <= irq_cause;
        else if (ex_mem.valid) intr_cause <= 32'd0;
    end

    lsu u_lsu (
        .offset     (ex_mem.result[1:0]),
        .funct3     (ex_mem.funct3),
        .we         (mem_store),
        .store_data (ex_mem.store_data),
        .wstrb      (dmem_wstrb),
        .wdata      (dmem_wdata),
        .rdata      (dmem_rdata),
        .load_data
    );
    assign dmem_addr   = {ex_mem.result[31:2], 2'b00};
    assign dmem_re     = mem_load;
    assign mem_wb_data = ex_mem.sys.csr ? csr_rdata :     // 【trap】
                         (ex_mem.ctrl.wb_sel == rv_pkg::WB_MEM) ? load_data : ex_mem.result;

    assign size      = (ex_mem.funct3[1:0] == 2'b00) ? 4'b0001 :
                       (ex_mem.funct3[1:0] == 2'b01) ? 4'b0011 : 4'b1111;
    assign size_bits = {{8{size[3]}}, {8{size[2]}}, {8{size[1]}}, {8{size[0]}}};

    always_ff @(posedge clk) begin
        if (rst) begin
            mem_wb <= '0;
        end else begin
            mem_wb.valid   <= ex_mem.valid && !take_irq;  // 【trap】被中断顶掉的指令不算执行过
            mem_wb.ctrl    <= ex_mem.ctrl;
            mem_wb.rd      <= ex_mem.rd;
            mem_wb.wb_data <= mem_wb_data;
            if (take_trap) mem_wb.ctrl.reg_we <= 1'b0;    // 【trap】引发异常的指令不写寄存器
            // 退休记录的后一半：到 MEM 才知道写了什么、存储器里读到了什么
            mem_wb.ret <= ex_mem.ret;
            mem_wb.ret.trap  <= take_exc;                 // 【trap】这五行
            mem_wb.ret.intr  <= intr_cause != 32'd0;
            mem_wb.ret.cause <= take_exc ? exc_cause : intr_cause;
            if (take_exc) mem_wb.ret.next_pc <= trap_target;
            if (do_mret)  mem_wb.ret.next_pc <= mepc;
            if (ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0 && !take_trap) begin
                mem_wb.ret.rd      <= ex_mem.rd;
                mem_wb.ret.rd_data <= mem_wb_data;
            end
            if (mem_load) begin
                mem_wb.ret.mem_addr  <= ex_mem.result;
                mem_wb.ret.mem_rmask <= size;
                mem_wb.ret.mem_rdata <= (dmem_rdata >> {ex_mem.result[1:0], 3'b000})
                                        & size_bits;
            end
            if (mem_store) begin
                mem_wb.ret.mem_addr  <= ex_mem.result;
                mem_wb.ret.mem_wmask <= size;
                mem_wb.ret.mem_wdata <= ex_mem.store_data & size_bits;
            end
        end
    end

    // ───────────────────────── WB：写回 ─────────────────────────
    // 寄存器堆的写口在上面 ID 段的例化里。指令走到这里才算“执行完”
    assign halt    = mem_wb.valid && mem_wb.ctrl.halt;
    assign illegal = mem_wb.valid && mem_wb.ctrl.illegal;

    always_comb begin
        ret       = mem_wb.ret;
        ret.valid = mem_wb.valid && !mem_wb.ctrl.illegal;
    end

    // ───────────────────────── 对付 hazard ─────────────────────────
    // stall：EX 段是一条取数指令，而 ID 段的指令马上要用它的结果。
    // 数据到 MEM 段的末尾才有，forwarding 来不及
    //        【trap】CSR 也是到 MEM 段才读，道理一样
    logic load_use;
    assign load_use = id_ex.valid && (id_ex.ctrl.mem_re || id_ex.sys.csr) && id_ex.rd != 5'd0
                      && ((id_ctrl.uses_rs1 && id_rs1 == id_ex.rd) ||
                          (id_ctrl.uses_rs2 && id_rs2 == id_ex.rd));
    assign stall    = STALL && if_id.valid && load_use;

    // flush：EX 段改了 PC，IF、ID 两段里的是顺着错误方向取进来的指令。
    // 遇到 ebreak 也一样：它后面的不该执行
    //        【trap】进 trap 和 mret 也要作废它们，外加 EX 段的那条（见 ex_mem 的复位条件）
    assign kill     = (FLUSH && redirect) || ex_stop || flush_all;
endmodule
