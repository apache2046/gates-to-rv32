// 饱和加法（有符号）：溢出时停在最大或最小值，不绕回去
module satadd #(
    parameter int W = 8
) (
    input  logic signed [W-1:0] a,              // 声明成 signed，下面的加法自动按有符号扩展
    input  logic signed [W-1:0] b,
    output logic signed [W-1:0] y
);
    logic signed [W:0] full;                    // 多一位，装得下真正的和

    assign full = a + b;

    always_comb begin
        if (full[W] == full[W-1]) y = full[W-1:0];            // 最高两位相同：没有溢出
        else                      y = {full[W], {(W-1){~full[W]}}};   // 正溢出 0111…，负溢出 1000…
    end
endmodule
