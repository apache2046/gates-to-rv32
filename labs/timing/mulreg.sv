// 16 位乘法，前后各一级寄存器：两级寄存器之间是一整个乘法器
module mulreg (
    input  logic        clk,
    input  logic [15:0] a,
    input  logic [15:0] b,
    output logic [31:0] p
);
    logic [15:0] a_q, b_q;

    always_ff @(posedge clk) begin
        a_q <= a;
        b_q <= b;
        p   <= a_q * b_q;                   // 一个周期里做完整个乘法
    end
endmodule
