// 处理器里和“算”有关的一条路：译码、选两个操作数、ALU。接法和 core_trap.sv 的 ID、EX 两段一样，只是中间没有寄存器
module exec_path (
    input  logic [31:0] insn,
    input  logic [31:0] rs1_data,
    input  logic [31:0] rs2_data,
    output logic        illegal,
    output logic        writes,         // 要把 ALU 的结果写进 rd，并且不做别的事
    output logic        uses_rs1,
    output logic        uses_rs2,
    output logic [31:0] y
);
    rv_pkg::ctrl_t ctrl;
    logic [31:0]   imm, a, b;

    decoder u_dec (.insn (insn), .ctrl (ctrl), .imm (imm));

    assign a = (ctrl.a_sel == rv_pkg::A_RS1)  ? rs1_data : 32'd0;        // 本篇只看 a 来自 rs1 的指令，pc 当作 0
    assign b = (ctrl.b_sel == rv_pkg::B_IMM)  ? imm      : rs2_data;

    alu u_alu (.a (a), .b (b), .op (alu_pkg::alu_op_t'(ctrl.alu_op)), .y (y));

    assign illegal  = ctrl.illegal;
    assign writes   = ctrl.reg_we && ctrl.wb_sel == rv_pkg::WB_ALU
                      && !ctrl.mem_re && !ctrl.mem_we && !ctrl.branch && !ctrl.jump && !ctrl.halt;
    assign uses_rs1 = ctrl.uses_rs1;
    assign uses_rs2 = ctrl.uses_rs2;

    logic unused;
    assign unused = ctrl.jalr;
endmodule
