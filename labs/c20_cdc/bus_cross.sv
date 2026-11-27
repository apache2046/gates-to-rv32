// 把 clk_a 域里的一个计数值送到 clk_b 域：每一位各过一个两级同步器。
// GRAY = 0：直接送二进制；GRAY = 1：送 Gray 码，到了对面再变回二进制。
module bus_cross #(
    parameter int W    = 4,
    parameter bit GRAY = 1'b0
) (
    input  logic         clk_a,
    input  logic         rst_a,
    input  logic         inc,           // clk_a 域：这一拍计数值加 1
    output logic [W-1:0] cnt_a,
    input  logic         clk_b,
    output logic [W-1:0] cnt_b          // clk_b 域看到的计数值
);
    logic [W-1:0] gray_a, x_a, x_b;

    gray_cnt #(.W(W)) u_cnt (.clk(clk_a), .rst(rst_a), .inc(inc), .bin(cnt_a), .gray(gray_a));

    assign x_a = GRAY ? gray_a : cnt_a;         // 过桥的那一组线，两种都直接来自触发器

    for (genvar i = 0; i < W; i++) begin : g_sync
        sync2 u (.clk(clk_b), .d(x_a[i]), .q(x_b[i]));

        // Gray → 二进制：第 i 位 = Gray 码从最高位到第 i 位全部异或起来
        assign cnt_b[i] = GRAY ? ^(x_b >> i) : x_b[i];
    end
endmodule
