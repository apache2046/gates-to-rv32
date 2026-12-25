// 同样的乘法器，给三个寄存器都加上同步复位。
module mul_rst (
    input  logic        clk,
    input  logic        rst,
    input  logic [15:0] a,
    input  logic [15:0] b,
    output logic [31:0] y
);
    logic [15:0] a_q, b_q;
    always_ff @(posedge clk)
        if (rst) begin
            a_q <= 16'd0;
            b_q <= 16'd0;
            y   <= 32'd0;
        end else begin
            a_q <= a;
            b_q <= b;
            y   <= a_q * b_q;
        end
endmodule
