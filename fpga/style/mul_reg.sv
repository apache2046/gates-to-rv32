// 16 位乘法，输入输出各寄存一级，没有复位。
module mul_reg (
    input  logic        clk,
    input  logic [15:0] a,
    input  logic [15:0] b,
    output logic [31:0] y
);
    logic [15:0] a_q, b_q;
    always_ff @(posedge clk) begin
        a_q <= a;
        b_q <= b;
        y   <= a_q * b_q;
    end
endmodule
