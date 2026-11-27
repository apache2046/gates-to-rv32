// 同一个乘法，中间多插一级寄存器，把它切成两段：
//   第一段：a 分别乘以 b 的低 8 位和高 8 位（两个小一半的乘法，同时做）
//   第二段：把两个部分积错开 8 位加起来
// 结果比 mulreg 晚一拍出来，但每一拍仍然可以送进一组新的 a、b。
module mulpipe (
    input  logic        clk,
    input  logic [15:0] a,
    input  logic [15:0] b,
    output logic [31:0] p
);
    logic [15:0] a_q, b_q;
    logic [23:0] lo, hi;                    // 16 位 × 8 位 = 24 位

    always_ff @(posedge clk) begin
        a_q <= a;
        b_q <= b;
        lo  <= a_q * b_q[7:0];              // 第一段
        hi  <= a_q * b_q[15:8];
        p   <= {8'd0, lo} + {hi, 8'd0};     // 第二段
    end
endmodule
