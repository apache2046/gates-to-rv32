// 点灯：每 2^(W-1) 个周期翻转一次
module blink #(
    parameter int W = 24
) (
    input  logic clk,
    output logic led
);
    logic [W-1:0] cnt = '0;                     // 只在 FPGA 上用，靠上电初值，不写复位
    always_ff @(posedge clk) cnt <= cnt + 1'b1;
    assign led = cnt[W-1];
endmodule
