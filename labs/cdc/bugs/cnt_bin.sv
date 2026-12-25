// 二进制的计数值直接过去，每一位各过一个同步器
module cnt_cross #(
    parameter int W = 4
) (
    input  logic         clk_a,
    input  logic         rst_a,
    input  logic         inc,
    output logic [W-1:0] cnt_a,
    input  logic         clk_b,
    output logic [W-1:0] cnt_b
);
    always_ff @(posedge clk_a) begin
        if (rst_a)    cnt_a <= '0;
        else if (inc) cnt_a <= cnt_a + 1'b1;
    end

    for (genvar i = 0; i < W; i++) begin : g_bit
        sync2 u_sync (.clk(clk_b), .d(cnt_a[i]), .q(cnt_b[i]));
    end
endmodule
