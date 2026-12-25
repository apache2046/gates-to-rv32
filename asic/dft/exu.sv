// 处理器执行级里的组合逻辑：RV32I 的 ALU，加上分支要用的三个比较（和单周期处理器里的写法一样）
module exu (
    input  logic [31:0] a,
    input  logic [31:0] b,
    input  logic [3:0]  op,
    output logic [31:0] y,
    output logic        eq,        // a == b
    output logic        lt,        // a < b，有符号
    output logic        ltu        // a < b，无符号
);
    alu u_alu (.a (a), .b (b), .op (alu_pkg::alu_op_t'(op)), .y (y));

    assign eq  = (a == b);
    assign lt  = ($signed(a) < $signed(b));
    assign ltu = (a < b);
endmodule
