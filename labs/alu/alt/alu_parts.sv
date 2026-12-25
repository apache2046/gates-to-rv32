// 和 alu.sv 功能一样，只是把四个部分各放进一个模块，好分别量出每一部分有多大

// 加、减，以及从减法里读出来的两种比较
module part_add (
    input  logic [31:0] a,
    input  logic [31:0] b,
    input  logic        sub,
    output logic [31:0] y,
    output logic        lt,
    output logic        ltu
);
    logic [31:0] b_eff;
    logic [32:0] sum;
    assign b_eff = sub ? ~b : b;
    assign sum   = {1'b0, a} + {1'b0, b_eff} + {32'b0, sub};
    assign y     = sum[31:0];
    assign ltu   = ~sum[32];
    assign lt    = (a[31] == b[31]) ? sum[31] : a[31];
endmodule

// 三种移位，各写各的
module part_shift (
    input  logic [31:0] a,
    input  logic [4:0]  shamt,
    output logic [31:0] sll,
    output logic [31:0] srl,
    output logic [31:0] sra
);
    assign sll = a << shamt;
    assign srl = a >> shamt;
    assign sra = $signed(a) >>> shamt;
endmodule

// 与、或、异或
module part_logic (
    input  logic [31:0] a,
    input  logic [31:0] b,
    output logic [31:0] y_and,
    output logic [31:0] y_or,
    output logic [31:0] y_xor
);
    assign y_and = a & b;
    assign y_or  = a | b;
    assign y_xor = a ^ b;
endmodule

// 看懂 op，从所有结果里选一个
module part_select (
    input  alu_pkg::alu_op_t op,
    input  logic [31:0]      sum,
    input  logic             lt,
    input  logic             ltu,
    input  logic [31:0]      sll,
    input  logic [31:0]      srl,
    input  logic [31:0]      sra,
    input  logic [31:0]      y_and,
    input  logic [31:0]      y_or,
    input  logic [31:0]      y_xor,
    output logic             sub,
    output logic [31:0]      y
);
    assign sub = (op == alu_pkg::ALU_SUB) || (op == alu_pkg::ALU_SLT) || (op == alu_pkg::ALU_SLTU);
    always_comb begin
        case (op)
            alu_pkg::ALU_SLL:  y = sll;
            alu_pkg::ALU_SLT:  y = {31'b0, lt};
            alu_pkg::ALU_SLTU: y = {31'b0, ltu};
            alu_pkg::ALU_XOR:  y = y_xor;
            alu_pkg::ALU_SRL:  y = srl;
            alu_pkg::ALU_SRA:  y = sra;
            alu_pkg::ALU_OR:   y = y_or;
            alu_pkg::ALU_AND:  y = y_and;
            default:           y = sum;
        endcase
    end
endmodule

module alu (
    input  logic [31:0]      a,
    input  logic [31:0]      b,
    input  alu_pkg::alu_op_t op,
    output logic [31:0]      y
);
    logic        sub, lt, ltu;
    logic [31:0] sum, sll, srl, sra, y_and, y_or, y_xor;

    part_add    u_add    (.a(a), .b(b), .sub(sub), .y(sum), .lt(lt), .ltu(ltu));
    part_shift  u_shift  (.a(a), .shamt(b[4:0]), .sll(sll), .srl(srl), .sra(sra));
    part_logic  u_logic  (.a(a), .b(b), .y_and(y_and), .y_or(y_or), .y_xor(y_xor));
    part_select u_select (.op(op), .sum(sum), .lt(lt), .ltu(ltu), .sll(sll), .srl(srl), .sra(sra),
                          .y_and(y_and), .y_or(y_or), .y_xor(y_xor), .sub(sub), .y(y));
endmodule
