// 多选一：四种运算的电路都在，case 只决定送出哪一个的结果
module alu4 (
    input  alu_pkg::op_t          op,           // 包里的名字写成 包名::名字
    input  logic [alu_pkg::W-1:0] a,
    input  logic [alu_pkg::W-1:0] b,
    output logic [alu_pkg::W-1:0] y
);
    always_comb begin
        unique case (op)                        // unique：四支互斥，而且一定有一支成立
            alu_pkg::OP_ADD: y = a + b;
            alu_pkg::OP_SUB: y = a - b;
            alu_pkg::OP_AND: y = a & b;
            alu_pkg::OP_OR:  y = a | b;
        endcase
    end
endmodule
