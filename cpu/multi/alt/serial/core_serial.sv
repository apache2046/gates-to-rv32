// 多周期 RV32I 处理器，配一个每周期只算一位的 ALU：凡是用到 ALU 的步骤都要等它
module core_serial #(
    parameter logic [31:0] RESET_PC = 32'h0000_0000
) (
    input  logic        clk,
    input  logic        rst,
    // 唯一的存储器端口，取指和访存共用。mem_valid 拉高以后，地址和数据保持不变，
    // 直到 mem_ready 为 1 的那个周期，这次访问就完成了；存储器想让它等几个周期都行
    output logic        mem_valid,
    input  logic        mem_ready,
    output logic [31:0] mem_addr,
    output logic [31:0] mem_wdata,
    output logic [3:0]  mem_wstrb,     // 写哪几个字节，全 0 就是读
    input  logic [31:0] mem_rdata,     // 只在 mem_ready 为 1 的周期里有效
    // 状态
    output logic        halt,
    output logic        illegal,
    output rv_pkg::retire_t ret
);
    typedef enum logic [2:0] {FETCH, DECODE, EXEC, MEM, BRANCH} state_t;
    state_t state, state_next;

    // ───────────────── 寄存器：除了寄存器堆，一共就这几个 ─────────────────
    logic [31:0] pc;                   // 取指时是这条指令的地址；走出 DECODE 以后，多半已经是下一条的
    logic [31:0] ir;                   // 正在做的指令
    logic [31:0] a;                    // 第一个操作数；取数和存数走到 EXEC 之后，换成地址
    logic        take;                 // 分支的比较结果

    // ───────────────── 译码：和单周期用的是同一个译码器 ─────────────────
    rv_pkg::ctrl_t ctrl;
    logic [31:0]   imm;
    logic [2:0]    funct3;
    decoder u_dec (.insn (ir), .ctrl, .imm);
    assign funct3 = ir[14:12];

    logic is_mem, is_auipc, pc_in_exec;
    assign is_mem     = ctrl.mem_re || ctrl.mem_we;
    assign is_auipc   = ctrl.reg_we && !ctrl.jump && (ctrl.a_sel == rv_pkg::A_PC);
    assign pc_in_exec = ctrl.jump || is_auipc;              // 这三条先写 rd，下一步再改 pc

    // 串行 ALU 一次要算 32 个周期，所以和存储器一样握手：alu_valid 拉高，操作数保持不变，等到 alu_ready
    logic alu_valid, alu_ready, step;
    assign alu_valid = !rst && ((state == EXEC) || (state == BRANCH) ||
                                (state == DECODE && !(ctrl.branch || ctrl.halt || ctrl.illegal)));
    assign step      = !alu_valid || alu_ready;             // 这一步的事做完了，可以往下走

    // ───────────────── 寄存器堆：离开 DECODE 之前读 rs1，之后读 rs2 ─────────────────
    logic        rd_we;
    logic [4:0]  raddr;
    logic [31:0] rd_data, rs;          // rs：DECODE 里是 rs1 的值，之后一直是 rs2 的值
    assign raddr = (state == FETCH)           ? mem_rdata[19:15] :
                   (state == DECODE && !step) ? ir[19:15] : ir[24:20];
    regfile_1r u_regs (.clk, .we (rd_we), .waddr (ir[11:7]), .wdata (rd_data), .raddr, .rdata (rs));

    // ───────────────── 唯一的 ALU：每个周期做一件事 ─────────────────
    logic [31:0] alu_a, alu_b, alu_y, exec_a, exec_b;
    logic [3:0]  alu_op, cmp_op;
    assign exec_a = (ctrl.a_sel == rv_pkg::A_PC)   ? pc    :          // 译码器要的两个操作数
                    (ctrl.a_sel == rv_pkg::A_ZERO) ? 32'd0 : a;
    assign exec_b = (ctrl.b_sel == rv_pkg::B_RS2)  ? rs    : imm;
    assign cmp_op = !funct3[2] ? alu_pkg::ALU_SUB  :                  // beq、bne：相减，看是不是 0
                     funct3[1] ? alu_pkg::ALU_SLTU : alu_pkg::ALU_SLT;
    always_comb begin
        alu_a  = pc;                                 // 没有特别说明，就算 pc + 4
        alu_b  = 32'd4;
        alu_op = alu_pkg::ALU_ADD;
        case (state)
            DECODE:
                if (is_auipc) alu_b = imm;           // pc + imm，写进 rd
            EXEC:
                if (ctrl.branch) begin               // 比较两个寄存器
                    alu_a  = a;
                    alu_b  = rs;
                    alu_op = cmp_op;
                end else if (!is_auipc) begin        // 运算、访存地址、跳转目标
                    alu_a  = exec_a;
                    alu_b  = exec_b;
                    alu_op = ctrl.alu_op;
                end
            BRANCH:
                if (take) alu_b = imm;               // 跳：pc + imm；不跳：pc + 4
            default: ;
        endcase
    end
    alu_serial u_alu (.clk, .rst, .valid (alu_valid), .ready (alu_ready),
                      .a (alu_a), .b (alu_b), .op (alu_pkg::alu_op_t'(alu_op)), .y (alu_y));

    // ───────────────── 每个沿上谁更新，换成什么 ─────────────────
    logic        fetched, done, pc_we;
    logic [31:0] pc_next, load_data;
    assign fetched = (state == FETCH) && mem_ready;
    assign pc_we   = !step ? 1'b0 :
                     (state == DECODE) ? !(ctrl.branch || pc_in_exec || ctrl.halt || ctrl.illegal) :
                     (state == EXEC)   ? pc_in_exec : (state == BRANCH);
    assign pc_next = {alu_y[31:1], alu_y[0] && !ctrl.jalr};
    assign rd_we   = !step ? 1'b0 :
                     (state == DECODE) ? pc_in_exec :
                     (state == EXEC)   ? ctrl.reg_we && !pc_in_exec && !is_mem :
                     (state == MEM)    ? ctrl.reg_we && mem_ready : 1'b0;
    assign rd_data = (ctrl.wb_sel == rv_pkg::WB_MEM) ? load_data : alu_y;

    always_ff @(posedge clk) begin
        if (fetched)         ir   <= mem_rdata;
        if (state == DECODE) a    <= rs;
        if (state == EXEC && step) a <= alu_y;            // 算完之前 a 是操作数，不能动
        if (state == EXEC)   take <= (funct3[2] ? alu_y[0] : (alu_y == 32'd0)) ^ funct3[0];
        if (rst)             pc   <= RESET_PC;
        else if (pc_we)      pc   <= pc_next;
    end

    // ───────────────── 下一步去哪里 ─────────────────
    always_comb begin
        state_next = state;
        if (step) case (state)
            FETCH:
                if (mem_ready) state_next = DECODE;
            DECODE:
                if (ctrl.halt || ctrl.illegal)                 state_next = DECODE;  // 停在这里
                else if (ctrl.reg_we || is_mem || ctrl.branch) state_next = EXEC;
                else                                           state_next = FETCH;   // fence 没有别的事
            EXEC:
                if (is_mem)           state_next = MEM;
                else if (ctrl.branch) state_next = BRANCH;
                else                  state_next = FETCH;
            MEM:
                if (mem_ready) state_next = FETCH;
            default:
                state_next = FETCH;
        endcase
    end
    always_ff @(posedge clk) begin
        if (rst) state <= FETCH;
        else     state <= state_next;
    end

    // ───────────────── 存储器端口 ─────────────────
    assign mem_valid = (state == FETCH || state == MEM) && !rst;
    assign mem_addr  = (state == MEM) ? {a[31:2], 2'b00} : pc;
    lsu u_lsu (.offset (a[1:0]), .funct3, .we (ctrl.mem_we && state == MEM), .store_data (rs),
               .wstrb (mem_wstrb), .wdata (mem_wdata), .rdata (mem_rdata), .load_data);

    assign halt    = (state == DECODE) && ctrl.halt;
    assign illegal = (state == DECODE) && ctrl.illegal;

    // ───────────────── 退休口：一条指令的最后一步报告 ─────────────────
    // 前几步的值这时已经被覆盖，所以要一路记下来。这些寄存器只为验证服务，没人接 ret 时会被整个删掉
    logic [31:0] v_pc, v_rs1, v_rd;
    logic [3:0]  size;
    logic [31:0] size_bits;
    always_ff @(posedge clk) begin
        if (fetched)         v_pc  <= pc;
        if (state == DECODE) v_rs1 <= rs;
        if (state == DECODE) v_rd  <= alu_y;
    end
    assign done      = (state == DECODE) ? state_next == FETCH || ctrl.halt :
                       (state == EXEC)   ? state_next == FETCH :
                       (state == MEM)    ? mem_ready : (state == BRANCH) && step;
    assign size      = (funct3[1:0] == 2'b00) ? 4'b0001 :
                       (funct3[1:0] == 2'b01) ? 4'b0011 : 4'b1111;
    assign size_bits = {{8{size[3]}}, {8{size[2]}}, {8{size[1]}}, {8{size[0]}}};

    assign ret.valid     = done && !rst;
    assign ret.pc        = (state == DECODE) ? pc : v_pc;
    assign ret.insn      = ir;
    assign ret.next_pc   = pc_we ? pc_next : pc;
    assign ret.rs1       = ctrl.uses_rs1 ? ir[19:15] : 5'd0;
    assign ret.rs1_data  = ctrl.uses_rs1 ? v_rs1 : 32'd0;
    assign ret.rs2       = ctrl.uses_rs2 ? ir[24:20] : 5'd0;
    assign ret.rs2_data  = ctrl.uses_rs2 ? rs : 32'd0;
    assign ret.rd        = ctrl.reg_we ? ir[11:7] : 5'd0;
    assign ret.rd_data   = (!ctrl.reg_we || ir[11:7] == 5'd0) ? 32'd0 :
                           pc_in_exec ? v_rd : rd_data;
    assign ret.mem_addr  = is_mem ? a : 32'd0;
    assign ret.mem_rmask = ctrl.mem_re ? size : 4'b0000;
    assign ret.mem_wmask = ctrl.mem_we ? size : 4'b0000;
    assign ret.mem_rdata = ctrl.mem_re ? (mem_rdata >> {a[1:0], 3'b000}) & size_bits : 32'd0;
    assign ret.mem_wdata = ctrl.mem_we ? rs & size_bits : 32'd0;
    assign ret.trap      = 1'b0;
    assign ret.intr      = 1'b0;
    assign ret.cause     = 32'd0;
endmodule
