// step4.sv 的一份拷贝，改坏了一处。先让测试去找，再来和原文件比较
// 第四步：加上条件分支（beq bne blt bge bltu bgeu）
module core_step (
    input  logic        clk,
    input  logic        rst,
    output logic [31:0] imem_addr,
    input  logic [31:0] imem_rdata,
    output logic [31:0] dmem_addr,
    output logic [31:0] dmem_wdata,
    output logic [3:0]  dmem_wstrb,
    input  logic [31:0] dmem_rdata,
    output logic        halt
);
    // 取指：下一个 PC 不再总是 pc + 4
    logic [31:0] pc, pc_next, insn, alu_y;
    logic        take;                    // 这条分支成立，要跳
    assign imem_addr = pc;
    assign insn      = imem_rdata;
    assign halt      = (insn == 32'h0010_0073) && !rst;
    assign pc_next   = halt ? pc : take ? alu_y : pc + 32'd4;

    always_ff @(posedge clk) begin
        if (rst) pc <= 32'd0;
        else     pc <= pc_next;
    end

    // 这条指令是哪一类
    logic       is_reg, is_imm, is_load, is_store, is_branch;
    logic [2:0] funct3;
    assign is_reg    = (insn[6:0] == rv_pkg::OP_REG);
    assign is_imm    = (insn[6:0] == rv_pkg::OP_IMM);
    assign is_load   = (insn[6:0] == rv_pkg::OP_LOAD);
    assign is_store  = (insn[6:0] == rv_pkg::OP_STORE);
    assign is_branch = (insn[6:0] == rv_pkg::OP_BRANCH);
    assign funct3    = insn[14:12];

    // 立即数：I、S、B 三种格式
    logic [31:0] imm_i, imm_s, imm_b, imm;
    assign imm_i = {{20{insn[31]}}, insn[31:20]};
    assign imm_s = {{20{insn[31]}}, insn[31:25], insn[11:7]};
    assign imm_b = {{19{insn[31]}}, insn[31], insn[7], insn[30:25], insn[11:8], 1'b0};
    assign imm   = is_store ? imm_s : is_branch ? imm_b : imm_i;

    // 寄存器堆
    logic [31:0] rs1_data, rs2_data, load_data, wb_data;
    logic        reg_we;
    assign reg_we  = (is_reg || is_imm || is_load) && !rst;
    assign wb_data = is_load ? load_data : alu_y;

    regfile u_regs (
        .clk,
        .we     (reg_we),
        .waddr  (insn[11:7]),
        .wdata  (wb_data),
        .raddr1 (insn[19:15]), .rdata1 (rs1_data),
        .raddr2 (insn[24:20]), .rdata2 (rs2_data)
    );

    // 比较两个寄存器：ALU 这时正忙着算目标地址，比较另用一组电路
    logic eq, lt, ltu, cond;
    assign eq  = (rs1_data == rs2_data);
    assign lt  = ($signed(rs1_data) < $signed(rs2_data));
    assign ltu = (rs1_data < rs2_data);
    always_comb begin
        case (funct3)
            3'b000:  cond = eq;           // beq
            3'b001:  cond = !eq;          // bne
            3'b100:  cond = lt;           // blt
            3'b101:  cond = !lt;          // bge
            3'b110:  cond = ltu;          // bltu
            default: cond = !ltu;         // bgeu
        endcase
    end
    assign take = is_branch && cond;

    // ALU：分支指令用它算目标地址 pc + imm，所以 a 输入也要二选一
    logic [31:0] alu_a, alu_b;
    logic        alt;
    logic [3:0]  alu_op;
    assign alu_a  = is_branch ? pc + 32'd4 : rs1_data;
    assign alu_b  = is_reg ? rs2_data : imm;
    assign alt    = insn[30] && (is_reg || funct3 == 3'b101);
    assign alu_op = (is_reg || is_imm) ? {alt, funct3} : alu_pkg::ALU_ADD;
    alu u_alu (.a (alu_a), .b (alu_b), .op (alu_pkg::alu_op_t'(alu_op)), .y (alu_y));

    // 访存
    assign dmem_addr = {alu_y[31:2], 2'b00};
    lsu u_lsu (
        .offset     (alu_y[1:0]),
        .funct3     (funct3),
        .we         (is_store && !rst),
        .store_data (rs2_data),
        .wstrb      (dmem_wstrb),
        .wdata      (dmem_wdata),
        .rdata      (dmem_rdata),
        .load_data
    );
endmodule
