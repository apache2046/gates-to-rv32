// step2.sv 的一份拷贝，改坏了一处。先让测试去找，再来和原文件比较
// 第二步：加上立即数运算（addi slti sltiu xori ori andi slli srli srai）
module core_step (
    input  logic        clk,
    input  logic        rst,
    output logic [31:0] imem_addr,
    input  logic [31:0] imem_rdata,
    output logic        halt
);
    // 取指
    logic [31:0] pc, insn;
    assign imem_addr = pc;
    assign insn      = imem_rdata;
    assign halt      = (insn == 32'h0010_0073) && !rst;

    always_ff @(posedge clk) begin
        if (rst)        pc <= 32'd0;
        else if (!halt) pc <= pc + 32'd4;
    end

    // 这条指令是哪一类
    logic       is_reg, is_imm;
    logic [2:0] funct3;
    assign is_reg = (insn[6:0] == rv_pkg::OP_REG);
    assign is_imm = (insn[6:0] == rv_pkg::OP_IMM);
    assign funct3 = insn[14:12];

    // 立即数：指令的高 12 位，按有符号数扩展到 32 位
    logic [31:0] imm;
    assign imm = {20'b0, insn[31:20]};

    // 寄存器堆
    logic [31:0] rs1_data, rs2_data, alu_y;
    logic        reg_we;
    assign reg_we = (is_reg || is_imm) && !rst;

    regfile u_regs (
        .clk,
        .we     (reg_we),
        .waddr  (insn[11:7]),
        .wdata  (alu_y),
        .raddr1 (insn[19:15]), .rdata1 (rs1_data),
        .raddr2 (insn[24:20]), .rdata2 (rs2_data)
    );

    // ALU：b 输入二选一；第 30 位只对寄存器运算和右移有意义，在别的指令里它是立即数的一位
    logic [31:0] alu_b;
    logic        alt;
    logic [3:0]  alu_op;
    assign alu_b  = is_imm ? imm : rs2_data;
    assign alt    = insn[30] && (is_reg || funct3 == 3'b101);
    assign alu_op = {alt, funct3};
    alu u_alu (.a (rs1_data), .b (alu_b), .op (alu_pkg::alu_op_t'(alu_op)), .y (alu_y));
endmodule
