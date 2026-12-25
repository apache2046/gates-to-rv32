// ALU 的第三种写法：加法器共用，三种移位也共用一个右移器。功能和 alu.sv 完全一样
module alu (
    input  logic [31:0]      a,
    input  logic [31:0]      b,
    input  alu_pkg::alu_op_t op,
    output logic [31:0]      y
);
    logic        sub;
    logic [31:0] b_eff, add_y;
    logic [32:0] sum;

    assign sub   = (op == alu_pkg::ALU_SUB) || (op == alu_pkg::ALU_SLT)
                                            || (op == alu_pkg::ALU_SLTU);
    assign b_eff = sub ? ~b : b;
    assign sum   = {1'b0, a} + {1'b0, b_eff} + {32'b0, sub};
    assign add_y = sum[31:0];

    logic lt, ltu;
    assign ltu = ~sum[32];
    assign lt  = (a[31] == b[31]) ? sum[31] : a[31];

    // ── 一个移位器做三种移位，见 shifter.sv ──
    logic [31:0] sh;
    shifter u_shift (.d(a), .shamt(b[4:0]), .y(sh),
                     .left (op == alu_pkg::ALU_SLL),
                     .arith(op == alu_pkg::ALU_SRA));

    always_comb begin
        case (op)
            alu_pkg::ALU_SLL:  y = sh;
            alu_pkg::ALU_SRL:  y = sh;
            alu_pkg::ALU_SRA:  y = sh;
            alu_pkg::ALU_SLT:  y = {31'b0, lt};
            alu_pkg::ALU_SLTU: y = {31'b0, ltu};
            alu_pkg::ALU_XOR:  y = a ^ b;
            alu_pkg::ALU_OR:   y = a | b;
            alu_pkg::ALU_AND:  y = a & b;
            default:           y = add_y;
        endcase
    end
endmodule
