// 16 位乘法，现在切成两段（和实验里的 mulpipe 一样）。最慢的是第一段：两个 16 × 8 的乘法。
// 请再切一刀，变成三段：
//   第一段：a 分别乘以 b 的四个 4 位小段，得到四个部分积
//   第二段：两两相加，剩两个数
//   第三段：再加一次，得到结果
// 要求：结果隔 4 个上升沿出来（现在是 3 个），每个周期仍然能送进一组新的数；最高频率的中位数不低于 97 MHz
module cut3 (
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
