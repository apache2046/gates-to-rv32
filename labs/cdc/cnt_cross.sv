// 把 clk_a 域里的计数值送到 clk_b 域：过去的是格雷码，每一位各过一个同步器，到了对面再变回二进制。
module cnt_cross #(
    parameter int W = 4
) (
    input  logic         clk_a,
    input  logic         rst_a,
    input  logic         inc,               // clk_a 域：计数值加 1
    output logic [W-1:0] cnt_a,
    input  logic         clk_b,
    output logic [W-1:0] cnt_b              // clk_b 域看到的计数值
);
    logic [W-1:0] gray_a, gray_w, gray_b;

    gray_cnt #(.W(W)) u_cnt  (.clk(clk_a), .rst(rst_a), .inc(inc), .bin(cnt_a), .gray(gray_a));
    wires    #(.W(W)) u_wire (.a(gray_a), .y(gray_w));      // 从一边走到另一边的那几根线

    for (genvar i = 0; i < W; i++) begin : g_bit
        sync2 u_sync (.clk(clk_b), .d(gray_w[i]), .q(gray_b[i]));
        assign cnt_b[i] = ^(gray_b >> i);   // Gray → 二进制：第 i 位 = 从最高位到第 i 位全部异或起来
    end
endmodule
