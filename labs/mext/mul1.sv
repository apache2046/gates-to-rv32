// 一个周期做完的乘法：两头是寄存器，中间是整个 33 × 33 位的有符号乘法。op 就是指令里的 funct3[1:0]。
module mul1 (
    input  logic        clk,
    input  logic [31:0] a,
    input  logic [31:0] b,
    input  logic [1:0]  op,             // 00 mul，01 mulh，10 mulhsu，11 mulhu
    output logic [31:0] y
);
    logic [31:0]        a_q, b_q;
    logic [1:0]         op_q;
    logic signed [32:0] xa, xb;         // 多一位：无符号数补 0，有符号数补符号位
    logic signed [63:0] p;
    assign xa = {a_q[31] && op_q != 2'b11, a_q};
    assign xb = {b_q[31] && !op_q[1], b_q};
    assign p  = xa * xb;

    always_ff @(posedge clk) begin
        a_q  <= a;
        b_q  <= b;
        op_q <= op;
        y    <= (op_q == 2'b00) ? p[31:0] : p[63:32];
    end
endmodule
