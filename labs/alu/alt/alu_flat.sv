// ALU 的另一种写法：每种运算各写各的，最后选一个。功能和 alu.sv 完全一样
module alu (
    input  logic [31:0]      a,
    input  logic [31:0]      b,
    input  alu_pkg::alu_op_t op,
    output logic [31:0]      y
);
    logic [4:0] shamt;
    assign shamt = b[4:0];

    always_comb begin
        case (op)
            alu_pkg::ALU_ADD:  y = a + b;
            alu_pkg::ALU_SUB:  y = a - b;
            alu_pkg::ALU_SLL:  y = a << shamt;
            alu_pkg::ALU_SLT:  y = {31'b0, $signed(a) < $signed(b)};
            alu_pkg::ALU_SLTU: y = {31'b0, a < b};
            alu_pkg::ALU_XOR:  y = a ^ b;
            alu_pkg::ALU_SRL:  y = a >> shamt;
            alu_pkg::ALU_SRA:  y = $signed(a) >>> shamt;
            alu_pkg::ALU_OR:   y = a | b;
            alu_pkg::ALU_AND:  y = a & b;
            default:           y = a + b;
        endcase
    end
endmodule
