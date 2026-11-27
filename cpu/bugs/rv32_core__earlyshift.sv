// 错误 E2：提前一拍算，却忘了下一拍流水线会往前走一级：和 rs1 比的还是 MEM 段的 rd
// （由 rv32_core.sv 改一处得到：else fwd_q <= {id_ex.valid && id_ex.ctrl.reg_we && id_ex.insn[11:7] != 5'd0 && id_ex.insn[11:7] == id_rs1,  →  else fwd_q <= {ex_mem.valid && ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0 && ex_mem.rd == id_rs1,）
// 完整的处理器核：rv32_pipe 的五级流水（转发、停顿、冲刷都在），再加上 CSR、例外和中断（第 14 章）。
// 对外多一个输入 irq_timer。和 rv32_pipe.sv 相比新增的部分都标着【陷入】。
//
// 陷入的规矩只有一条：所有例外和中断，都等指令走到 MEM 段才处理。
// 这时比它老的指令都已经做完，比它年轻的（IF、ID、EX 里的三条）还什么都没改，一笔勾销即可。
module rv32_core #(
    parameter bit PRECISE_USES = 1'b0          // 见 ID 段 id_uses_rs1 处的说明
) (
    input  logic        clk,
    input  logic        rst,
    // 取指口
    output logic [31:0] imem_addr,
    input  logic [31:0] imem_rdata,
    // 访存口
    output logic [31:0] dmem_addr,
    output logic        dmem_re,
    output logic [31:0] dmem_wdata,
    output logic [3:0]  dmem_wstrb,
    input  logic [31:0] dmem_rdata,
    // 【陷入】定时器的中断请求（一直保持到处理程序把它撤掉）
    input  logic        irq_timer,
    // 状态
    output logic        halt,
    output logic        illegal,
    // 退休口
    output rv_pkg::retire_t ret
);
    // ───────────────────────── 四组级间寄存器 ─────────────────────────
    // 每一组都带着 valid：为 0 表示这一级现在是个“气泡”，里面没有指令
    // 【陷入】SYSTEM 指令和例外的信息，和控制信号一样跟着指令往后走
    typedef struct packed {
        logic            csr;         // 是一条 CSR 指令
        logic [1:0]      csr_op;      // 01 写入，10 置位，11 清零
        logic            csr_wen;     // 确实要写
        logic            csr_imm;     // 源操作数是 5 位立即数，不是 rs1
        logic            mret;
        logic            exc;         // 这条指令引发了例外
        logic [3:0]      cause;       // 例外的原因（mcause 的值）
        logic [31:0]     tval;        // 附带的信息（mtval 的值）
    } sys_t;

    typedef struct packed {
        logic            valid;
        logic [31:0]     pc;
        logic [31:0]     insn;
    } if_id_t;

    typedef struct packed {
        logic            valid;
        logic [31:0]     pc;
        logic [31:0]     insn;
        rv_pkg::ctrl_t   ctrl;        // 译码器给出的控制信号，跟着指令一起往后走
        logic [31:0]     imm;
        logic [31:0]     rs1_data;    // 在 ID 级从寄存器堆读到的值
        logic [31:0]     rs2_data;
        logic            uses_rs1;
        logic            uses_rs2;
        sys_t            sys;
    } id_ex_t;

    typedef struct packed {
        logic            valid;
        logic [31:0]     pc;          // 【陷入】要记进 mepc
        logic [11:0]     csr_addr;
        sys_t            sys;
        rv_pkg::ctrl_t   ctrl;
        logic [4:0]      rd;
        logic [2:0]      funct3;
        logic [31:0]     result;      // ALU 的结果；对 jal / jalr 是返回地址 PC + 4；对 CSR 指令是要写进 CSR 的源操作数
        logic [31:0]     store_data;  // 存数指令要写的数据
        rv_pkg::retire_t ret;         // 退休记录，边走边填（仅供验证）
    } ex_mem_t;

    typedef struct packed {
        logic            valid;
        rv_pkg::ctrl_t   ctrl;
        logic [4:0]      rd;
        logic [31:0]     wb_data;     // 要写回寄存器堆的值
        rv_pkg::retire_t ret;
    } mem_wb_t;

    if_id_t  if_id;
    id_ex_t  id_ex;
    ex_mem_t ex_mem;
    mem_wb_t mem_wb;

    // 冒险处理用到的三个信号，定义在后面
    logic        stall;               // ID 级的指令要等一拍：PC 和 IF/ID 保持不动，往 EX 送一个气泡
    logic        kill;                // 作废 IF、ID 两级里的指令
    logic        redirect;            // EX 级决定改变 PC
    logic [31:0] target;

    // 【陷入】MEM 段的决定
    logic        take_irq;            // 响应中断：MEM 段的这条指令不执行了，以后再来
    logic        take_exc;            // MEM 段的这条指令引发例外
    logic        take_trap;           // 以上两者之一：跳到 mtvec
    logic        do_mret;             // MEM 段是 mret：跳回 mepc
    logic        flush_all;           // 作废 IF、ID、EX 三段里的指令
    logic [31:0] mtvec, mepc;

    // ───────────────────────── IF：取指 ─────────────────────────
    logic [31:0] pc;
    logic        stopped;             // 已经遇到 ebreak：不再取新的指令

    always_ff @(posedge clk) begin
        if (rst)                      pc <= 32'd0;
        else if (take_trap)           pc <= mtvec;            // 【陷入】最老的指令说了算
        else if (do_mret)             pc <= mepc;
        else if (redirect)            pc <= target;
        else if (!stall && !stopped)  pc <= pc + 32'd4;
    end
    assign imem_addr = pc;

    always_ff @(posedge clk) begin
        if (rst || kill) begin
            if_id <= '0;
        end else if (!stall) begin
            if_id.valid <= !stopped;
            if_id.pc    <= pc;
            if_id.insn  <= imem_rdata;
        end
    end

    // ───────────────────────── ID：译码、读寄存器 ─────────────────────────
    rv_pkg::ctrl_t id_ctrl;
    logic [31:0]   id_imm, id_rs1_data, id_rs2_data;
    logic [4:0]    id_rs1, id_rs2;
    logic          id_uses_rs1, id_uses_rs2;

    decoder u_dec (.insn (if_id.insn), .ctrl (id_ctrl), .imm (id_imm));

    assign id_rs1      = if_id.insn[19:15];
    assign id_rs2      = if_id.insn[24:20];
    // 【陷入】译码器只认得 ebreak，别的 SYSTEM 指令它一律报“非法”。在这里把它们认出来，并整理出例外信息
    logic id_csr, id_ecall, id_mret, id_wfi;
    assign id_csr   = (if_id.insn[6:0] == rv_pkg::OP_SYSTEM) && if_id.insn[13:12] != 2'b00;   // csrrw csrrs csrrc 和带 i 的三条
    assign id_ecall = (if_id.insn == 32'h0000_0073);
    assign id_mret  = (if_id.insn == 32'h3020_0073);
    assign id_wfi   = (if_id.insn == 32'h1050_0073);

    rv_pkg::ctrl_t ctrl_d;            // 修正之后的控制信号
    sys_t          sys_d;
    always_comb begin
        ctrl_d = id_ctrl;
        ctrl_d.illegal = 1'b0;
        sys_d  = '0;
        if (id_csr) begin
            ctrl_d.reg_we = 1'b1;                              // rd = CSR 的旧值
            sys_d.csr     = 1'b1;
            sys_d.csr_op  = if_id.insn[13:12];
            sys_d.csr_imm = if_id.insn[14];
            sys_d.csr_wen = (if_id.insn[13:12] == 2'b01) || (if_id.insn[19:15] != 5'd0);
            sys_d.tval    = if_id.insn;                        // 万一没有这个 CSR，mtval 要的是指令本身
        end else if (id_mret) begin
            sys_d.mret = 1'b1;
        end else if (id_wfi) begin
            ;                                                  // wfi：当作空操作
        end else if (id_ecall || id_ctrl.illegal) begin
            ctrl_d      = '0;                                  // 有例外的指令什么都不许做
            sys_d.exc   = 1'b1;
            sys_d.cause = id_ecall ? 4'd11 : 4'd2;
            sys_d.tval  = id_ecall ? 32'd0 : if_id.insn;
        end
    end

    // 这条指令读不读 rs1、rs2：只看 opcode 就能知道的那部分。
    // PRECISE_USES = 1 时再排除“其实不读”的几种情形（有例外的指令、mret、wfi、带立即数的 CSR 指令）。
    // 多算成“要读”并不会出错，最多白停顿一拍；可它少等了一大串判断，见第 16 章
    logic rs1_by_opcode, rs2_by_opcode, rs1_exact, rs2_exact;
    assign rs1_by_opcode = (id_ctrl.a_sel == rv_pkg::A_RS1) || id_ctrl.branch;
    assign rs2_by_opcode = (id_ctrl.b_sel == rv_pkg::B_RS2) || id_ctrl.branch || id_ctrl.mem_we;
    assign rs1_exact     = !sys_d.exc && ((id_ctrl.a_sel == rv_pkg::A_RS1 && !id_csr && !id_mret && !id_wfi)
                                          || id_ctrl.branch || (id_csr && !if_id.insn[14]));
    assign rs2_exact     = !sys_d.exc && rs2_by_opcode;
    assign id_uses_rs1   = PRECISE_USES ? rs1_exact : rs1_by_opcode;
    assign id_uses_rs2   = PRECISE_USES ? rs2_exact : rs2_by_opcode;

    // 写口接在 WB 级。BYPASS：WB 正在写的寄存器，ID 这一拍读到的就是新值
    regfile #(.BYPASS(1'b1)) u_regs (
        .clk,
        .we     (mem_wb.valid && mem_wb.ctrl.reg_we),
        .waddr  (mem_wb.rd),
        .wdata  (mem_wb.wb_data),
        .raddr1 (id_rs1), .rdata1 (id_rs1_data),
        .raddr2 (id_rs2), .rdata2 (id_rs2_data)
    );

    always_ff @(posedge clk) begin
        if (rst || kill || stall) begin
            id_ex <= '0;                                  // 气泡
        end else begin
            id_ex.valid    <= if_id.valid;
            id_ex.pc       <= if_id.pc;
            id_ex.insn     <= if_id.insn;
            id_ex.ctrl     <= ctrl_d;
            id_ex.imm      <= id_imm;
            id_ex.rs1_data <= id_rs1_data;
            id_ex.rs2_data <= id_rs2_data;
            id_ex.uses_rs1 <= id_uses_rs1;
            id_ex.uses_rs2 <= id_uses_rs2;
            id_ex.sys      <= sys_d;
        end
    end

    // ───────────────────────── EX：执行 ─────────────────────────
    logic [4:0]  ex_rs1, ex_rs2;
    logic [2:0]  ex_funct3;
    logic [31:0] ex_rs1_data, ex_rs2_data;     // 经过转发之后，这条指令真正用的操作数
    logic [31:0] alu_a, alu_b, alu_y, ex_pc4;

    assign ex_rs1    = id_ex.insn[19:15];
    assign ex_rs2    = id_ex.insn[24:20];
    assign ex_funct3 = id_ex.insn[14:12];
    assign ex_pc4    = id_ex.pc + 32'd4;

    // 转发：离得最近的生产者优先。MEM 级的结果比 WB 级的新
    logic fwd1_mem, fwd1_wb, fwd2_mem, fwd2_wb;
    // 定义了宏 CORE_EARLY_FWD 时，这四个信号改成提前一拍算好的版本（在本文件末尾，第 19 章）
`ifndef CORE_EARLY_FWD
    assign fwd1_mem = ex_mem.valid && ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0 && ex_mem.rd == ex_rs1;
    assign fwd1_wb  = mem_wb.valid && mem_wb.ctrl.reg_we && mem_wb.rd != 5'd0 && mem_wb.rd == ex_rs1;
    assign fwd2_mem = ex_mem.valid && ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0 && ex_mem.rd == ex_rs2;
    assign fwd2_wb  = mem_wb.valid && mem_wb.ctrl.reg_we && mem_wb.rd != 5'd0 && mem_wb.rd == ex_rs2;
`endif

    assign ex_rs1_data = fwd1_mem ? ex_mem.result : fwd1_wb ? mem_wb.wb_data : id_ex.rs1_data;
    assign ex_rs2_data = fwd2_mem ? ex_mem.result : fwd2_wb ? mem_wb.wb_data : id_ex.rs2_data;

    always_comb begin
        case (id_ex.ctrl.a_sel)
            rv_pkg::A_PC:   alu_a = id_ex.pc;
            rv_pkg::A_ZERO: alu_a = 32'd0;
            default:        alu_a = ex_rs1_data;
        endcase
    end
    assign alu_b = (id_ex.ctrl.b_sel == rv_pkg::B_IMM) ? id_ex.imm : ex_rs2_data;

    alu u_alu (.a (alu_a), .b (alu_b), .op (alu_pkg::alu_op_t'(id_ex.ctrl.alu_op)), .y (alu_y));

    logic eq, lt, ltu, cond, ex_stop;
    assign eq  = (ex_rs1_data == ex_rs2_data);
    assign lt  = ($signed(ex_rs1_data) < $signed(ex_rs2_data));
    assign ltu = (ex_rs1_data < ex_rs2_data);

    always_comb begin
        case (ex_funct3)
            3'b000:  cond = eq;
            3'b001:  cond = !eq;
            3'b100:  cond = lt;
            3'b101:  cond = !lt;
            3'b110:  cond = ltu;
            default: cond = !ltu;
        endcase
    end

    // 分支和跳转在 EX 级才见分晓：这时后面已经跟进来两条指令了
    assign redirect = id_ex.valid && (id_ex.ctrl.jump || (id_ex.ctrl.branch && cond)) && !flush_all;
    assign target   = {alu_y[31:1], alu_y[0] && !id_ex.ctrl.jalr};
    assign ex_stop  = id_ex.valid && id_ex.ctrl.halt && !flush_all;

    // 【陷入】在 EX 段才看得出来的例外：跳转的目标不是 4 的倍数
    logic mis_pc;
    sys_t sys_x;
    assign mis_pc = (id_ex.ctrl.jump || (id_ex.ctrl.branch && cond)) && target[1];
    always_comb begin
        sys_x = id_ex.sys;
        if (mis_pc) begin
            sys_x.exc = 1'b1;  sys_x.cause = 4'd0;  sys_x.tval = target;
        end
    end

    always_ff @(posedge clk) begin
        if (rst)          stopped <= 1'b0;
        else if (ex_stop) stopped <= 1'b1;
    end

    always_ff @(posedge clk) begin
        if (rst || flush_all) begin
            ex_mem <= '0;                                 // 【陷入】EX 段的指令也作废
        end else begin
            ex_mem.valid      <= id_ex.valid;
            ex_mem.pc         <= id_ex.pc;
            ex_mem.csr_addr   <= id_ex.insn[31:20];
            ex_mem.sys        <= sys_x;
            ex_mem.ctrl       <= id_ex.ctrl;
            ex_mem.rd         <= id_ex.insn[11:7];
            ex_mem.funct3     <= ex_funct3;
            ex_mem.result     <= id_ex.sys.csr ? (id_ex.sys.csr_imm ? {27'b0, ex_rs1} : ex_rs1_data)
                               : (id_ex.ctrl.wb_sel == rv_pkg::WB_PC4) ? ex_pc4 : alu_y;
            ex_mem.store_data <= ex_rs2_data;
            // 退休记录的前一半
            ex_mem.ret          <= '0;
            ex_mem.ret.pc       <= id_ex.pc;
            ex_mem.ret.insn     <= id_ex.insn;
            ex_mem.ret.next_pc  <= ex_stop ? id_ex.pc : redirect ? target : ex_pc4;
            ex_mem.ret.rs1      <= id_ex.uses_rs1 ? ex_rs1 : 5'd0;
            ex_mem.ret.rs1_data <= id_ex.uses_rs1 ? ex_rs1_data : 32'd0;
            ex_mem.ret.rs2      <= id_ex.uses_rs2 ? ex_rs2 : 5'd0;
            ex_mem.ret.rs2_data <= id_ex.uses_rs2 ? ex_rs2_data : 32'd0;
        end
    end

    // ───────────────────────── MEM：访存 ─────────────────────────
    logic [31:0] load_data, mem_wb_data, data_mask;
    logic [3:0]  size_mask;
    logic        mem_load, mem_store;

    assign mem_load  = ex_mem.valid && ex_mem.ctrl.mem_re && !take_trap;     // 【陷入】要陷入的这一拍，不许碰存储器
    assign mem_store = ex_mem.valid && ex_mem.ctrl.mem_we && !take_trap;

    // ───────────────────────── 【陷入】在 MEM 段做决定 ─────────────────────────
    logic [31:0] csr_rdata;
    logic        csr_bad, irq_pending, exc_m, mis_mem;

    // 访存地址没对齐：半字的地址要是 2 的倍数，字的地址要是 4 的倍数（第 11 章形式验证找出来的那个洞）
    assign mis_mem   = (ex_mem.ctrl.mem_re || ex_mem.ctrl.mem_we)
                       && ((ex_mem.funct3[1:0] == 2'b01 && ex_mem.result[0]) || (ex_mem.funct3[1:0] == 2'b10 && ex_mem.result[1:0] != 2'b00));
    assign exc_m     = ex_mem.sys.exc || mis_mem || (ex_mem.sys.csr && csr_bad);   // 带过来的例外，加上到这里才看得出来的两种
    assign take_irq  = ex_mem.valid && irq_pending && !ex_mem.ctrl.halt;     // 中断优先：这条指令先不执行，回来再说
    assign take_exc  = ex_mem.valid && exc_m && !take_irq;
    assign take_trap = take_irq || take_exc;
    assign do_mret   = ex_mem.valid && ex_mem.sys.mret && !take_trap;
    assign flush_all = take_trap || do_mret;

    csr u_csr (
        .clk, .rst,
        .addr       (ex_mem.csr_addr),
        .op         (ex_mem.sys.csr_op),
        .wen        (ex_mem.sys.csr_wen),
        .src        (ex_mem.result),
        .commit     (ex_mem.valid && ex_mem.sys.csr && !take_trap),
        .rdata      (csr_rdata),
        .bad        (csr_bad),
        .trap       (take_trap),
        .trap_pc    (ex_mem.pc),
        .trap_cause (take_irq ? 32'h8000_0007 : ex_mem.sys.exc ? {28'b0, ex_mem.sys.cause}
                                              : mis_mem ? (ex_mem.ctrl.mem_we ? 32'd6 : 32'd4) : 32'd2),
        .trap_tval  (take_irq ? 32'd0 : (mis_mem && !ex_mem.sys.exc) ? ex_mem.result : ex_mem.sys.tval),
        .mret       (do_mret),
        .mtvec, .mepc,
        .irq_timer,
        .irq_pending
    );

    // 中断入口的记号：下一条走过 MEM 段的指令，就是处理程序的第一条（只为验证服务）
    logic intr_mark;
    always_ff @(posedge clk) begin
        if (rst)               intr_mark <= 1'b0;
        else if (take_irq)     intr_mark <= 1'b1;
        else if (ex_mem.valid) intr_mark <= 1'b0;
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
    assign mem_wb_data = ex_mem.sys.csr ? csr_rdata : (ex_mem.ctrl.wb_sel == rv_pkg::WB_MEM) ? load_data : ex_mem.result;

    assign size_mask = (ex_mem.funct3[1:0] == 2'b00) ? 4'b0001 : (ex_mem.funct3[1:0] == 2'b01) ? 4'b0011 : 4'b1111;
    assign data_mask = {{8{size_mask[3]}}, {8{size_mask[2]}}, {8{size_mask[1]}}, {8{size_mask[0]}}};

    always_ff @(posedge clk) begin
        if (rst) begin
            mem_wb <= '0;
        end else begin
            mem_wb.valid   <= ex_mem.valid && !take_irq;      // 【陷入】被中断顶掉的指令不算执行过
            mem_wb.ctrl    <= ex_mem.ctrl;
            mem_wb.rd      <= ex_mem.rd;
            mem_wb.wb_data <= mem_wb_data;
            if (take_trap) mem_wb.ctrl.reg_we <= 1'b0;        // 引发例外的指令不写寄存器
            // 退休记录的后一半
            mem_wb.ret      <= ex_mem.ret;
            mem_wb.ret.intr <= intr_mark;
            if (take_exc) begin
                mem_wb.ret.trap    <= 1'b1;
                mem_wb.ret.next_pc <= mtvec;
            end
            if (do_mret) mem_wb.ret.next_pc <= mepc;
            if (ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0 && !take_trap) begin
                mem_wb.ret.rd      <= ex_mem.rd;
                mem_wb.ret.rd_data <= mem_wb_data;
            end
            if (mem_load) begin
                mem_wb.ret.mem_addr  <= ex_mem.result;
                mem_wb.ret.mem_rmask <= size_mask;
                mem_wb.ret.mem_rdata <= (dmem_rdata >> {ex_mem.result[1:0], 3'b000}) & data_mask;
            end
            if (mem_store) begin
                mem_wb.ret.mem_addr  <= ex_mem.result;
                mem_wb.ret.mem_wmask <= size_mask;
                mem_wb.ret.mem_wdata <= ex_mem.store_data & data_mask;
            end
        end
    end

    // ───────────────────────── WB：写回 ─────────────────────────
    // 寄存器堆的写口在上面 ID 级的例化里。指令走到这里，才算“执行完”
    assign halt    = mem_wb.valid && mem_wb.ctrl.halt;
    assign illegal = 1'b0;                                // 【陷入】非法指令现在走例外，不再让处理器停下

    always_comb begin
        ret       = mem_wb.ret;
        ret.valid = mem_wb.valid;
    end

    // ───────────────────────── 冒险处理 ─────────────────────────
    // 停顿：EX 级是一条取数指令，而 ID 级的指令马上要用它的结果。数据要到 MEM 级末尾才有，转发来不及
    logic load_use;
    //       CSR 指令也一样：CSR 在 MEM 段才读（【陷入】）
    assign load_use = id_ex.valid && (id_ex.ctrl.mem_re || id_ex.sys.csr) && id_ex.insn[11:7] != 5'd0
                      && ((id_uses_rs1 && id_rs1 == id_ex.insn[11:7]) || (id_uses_rs2 && id_rs2 == id_ex.insn[11:7]));
    assign stall    = if_id.valid && load_use;

    // 冲刷：EX 级改了 PC，IF、ID 两级里的是顺着错误方向取进来的指令。遇到 ebreak 也一样：它后面的不该执行
    //       陷入和 mret 也要作废它们，外加 EX 级的那条（见 ex_mem 的复位条件）
    assign kill     = redirect || ex_stop || flush_all;

`ifdef CORE_EARLY_FWD
    // ───────────────────────── 【第 19 章】转发选择提前一拍算 ─────────────────────────
    // 提前一拍：指令还在 ID 段时就把四个转发选择算好，存进寄存器。
    // 下一拍它到了 EX 段，现在 EX 段的指令（id_ex）到了 MEM 段，现在 MEM 段的指令（ex_mem）到了 WB 段，
    // 所以拿它们的 rd 和 ID 段的 rs1、rs2 比。ID/EX 清成气泡的那一拍，这几个也一起清零。
    logic [3:0] fwd_q;
    always_ff @(posedge clk) begin
        if (rst || kill || stall) fwd_q <= '0;
        else fwd_q <= {ex_mem.valid && ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0       && ex_mem.rd == id_rs1,
                       ex_mem.valid && ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0       && ex_mem.rd == id_rs1,
                       id_ex.valid  && id_ex.ctrl.reg_we  && id_ex.insn[11:7] != 5'd0 && id_ex.insn[11:7] == id_rs2,
                       ex_mem.valid && ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0       && ex_mem.rd == id_rs2};
    end
    assign {fwd1_mem, fwd1_wb, fwd2_mem, fwd2_wb} = fwd_q;
`ifdef FORMAL
    // 形式验证时多查一条：提前算好的选择信号，每一拍都和现算的一模一样
    always @(posedge clk)
        if (!rst)
            assert ({fwd1_mem, fwd1_wb, fwd2_mem, fwd2_wb} ==
                    {ex_mem.valid && ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0 && ex_mem.rd == ex_rs1,
                     mem_wb.valid && mem_wb.ctrl.reg_we && mem_wb.rd != 5'd0 && mem_wb.rd == ex_rs1,
                     ex_mem.valid && ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0 && ex_mem.rd == ex_rs2,
                     mem_wb.valid && mem_wb.ctrl.reg_we && mem_wb.rd != 5'd0 && mem_wb.rd == ex_rs2});
`endif
`endif
endmodule
