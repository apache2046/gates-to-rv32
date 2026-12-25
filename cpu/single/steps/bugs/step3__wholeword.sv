// step3.sv 的一份拷贝，改坏了一处。先让测试去找，再来和原文件比较
// 第三步：加上访存（lb lh lw lbu lhu sb sh sw）
module core_step (
    input  logic        clk,
    input  logic        rst,
    output logic [31:0] imem_addr,
    input  logic [31:0] imem_rdata,
    output logic [31:0] dmem_addr,        // 访存口：地址……
    output logic [31:0] dmem_wdata,       // ……要写的数据，写哪几个字节
    output logic [3:0]  dmem_wstrb,
    input  logic [31:0] dmem_rdata,       // ……当个周期读到的整个字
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
    logic       is_reg, is_imm, is_load, is_store;
    logic [2:0] funct3;
    assign is_reg   = (insn[6:0] == rv_pkg::OP_REG);
    assign is_imm   = (insn[6:0] == rv_pkg::OP_IMM);
    assign is_load  = (insn[6:0] == rv_pkg::OP_LOAD);
    assign is_store = (insn[6:0] == rv_pkg::OP_STORE);
    assign funct3   = insn[14:12];

    // 立即数：存数指令的 12 位被拆成了两段
    logic [31:0] imm;
    assign imm = is_store ? {{20{insn[31]}}, insn[31:25], insn[11:7]}
                          : {{20{insn[31]}}, insn[31:20]};

    // 寄存器堆：写回的要么是 ALU 的结果，要么是从存储器取来的数
    logic [31:0] rs1_data, rs2_data, alu_y, load_data, wb_data;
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

    // ALU：访存指令用它算地址，做的总是加法
    logic [31:0] alu_b;
    logic        alt;
    logic [3:0]  alu_op;
    assign alu_b  = is_reg ? rs2_data : imm;
    assign alt    = insn[30] && (is_reg || funct3 == 3'b101);
    assign alu_op = (is_load || is_store) ? alu_pkg::ALU_ADD : {alt, funct3};
    alu u_alu (.a (rs1_data), .b (alu_b), .op (alu_pkg::alu_op_t'(alu_op)), .y (alu_y));

    // 访存：存储器一次读写一个字，挑字节的事交给 lsu
    assign dmem_addr = {alu_y[31:2], 2'b00};
    assign dmem_wstrb = (is_store && !rst) ? 4'b1111 : 4'b0000;
    lsu u_lsu (
        .offset     (alu_y[1:0]),
        .funct3     (funct3),
        .we         (is_store && !rst),
        .store_data (rs2_data),
        .wstrb      (),
        .wdata      (dmem_wdata),
        .rdata      (dmem_rdata),
        .load_data
    );
endmodule
