// 第一步：只认得寄存器运算（add sub sll slt sltu xor srl sra or and）的处理器
module core_step (
    input  logic        clk,
    input  logic        rst,
    output logic [31:0] imem_addr,        // 取指：给出地址……
    input  logic [31:0] imem_rdata,       // ……当个周期就读到指令
    output logic        halt              // 遇到 ebreak，停在原地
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

    // 读两个源寄存器；是寄存器运算，就在时钟沿把结果写进 rd
    logic [31:0] rs1_data, rs2_data, alu_y;
    logic        reg_we;
    assign reg_we = (insn[6:0] == rv_pkg::OP_REG) && !rst;

    regfile u_regs (
        .clk,
        .we     (reg_we),
        .waddr  (insn[11:7]),
        .wdata  (alu_y),
        .raddr1 (insn[19:15]), .rdata1 (rs1_data),
        .raddr2 (insn[24:20]), .rdata2 (rs2_data)
    );

    // 做哪种运算，指令里的这 4 位直接告诉 ALU
    logic [3:0] alu_op;
    assign alu_op = {insn[30], insn[14:12]};
    alu u_alu (.a (rs1_data), .b (rs2_data), .op (alu_pkg::alu_op_t'(alu_op)), .y (alu_y));
endmodule
