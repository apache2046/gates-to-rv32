// 转置型，系数错开一个位置。图上看不出来
module fir_transposed (
    input  logic               clk, rst,
    input  logic signed [15:0] x,               // 每个周期来一个样本
    output logic signed [15:0] y
);
    logic signed [15:0] xr;
    logic [15:0][31:0]  s;                      // 没有加完的和：s[15] 刚开始，s[0] 已经加满十六个
    always_ff @(posedge clk) begin
        xr    <= rst ? '0 : x;
        s[15] <= '0;                            // 错在这里：系数整个错开了一个位置
        for (int k = 0; k < 15; k++) s[k] <= rst ? '0 : s[k + 1] + fir_pkg::tap(xr, k + 1);
        y     <= rst ? '0 : fir_pkg::round(s[0]);
    end
endmodule
