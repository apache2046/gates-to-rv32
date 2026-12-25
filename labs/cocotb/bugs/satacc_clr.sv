// 有错的 satacc，错误 二：由 satacc.sv 改了一处得到。错在哪里，先自己找。
// 饱和累加器（练习 model 的被测电路）。每个时钟沿：
//   rst 或 clr 为 1：y 清零（clr 和 en 同时为 1 时，clr 优先）
//   en 为 1：y 加上有符号的 x。结果超过 +127 就停在 +127，低于 -128 就停在 -128
//   都不是：y 保持
// sat 为 1 表示：最近一次加法发生了饱和。清零时 sat 也清零
module satacc (
    input  logic              clk, rst, clr, en,
    input  logic signed [7:0] x,
    output logic signed [7:0] y,
    output logic              sat
);
    logic signed [8:0] sum;                       // 多一位，加出来不会绕回去
    logic              over, under;

    assign sum   = {y[7], y} + {x[7], x};
    assign over  = (sum > 9'sd127);
    assign under = (sum < -9'sd128);

    always_ff @(posedge clk) begin
        if (rst || (clr && !en)) begin
            y   <= 8'sd0;
            sat <= 1'b0;
        end else if (en) begin
            y   <= over ? 8'sd127 : under ? -8'sd128 : sum[7:0];
            sat <= over || under;
        end
    end
endmodule
