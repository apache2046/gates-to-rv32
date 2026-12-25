// 独热多选一：每一路先和自己的选择位相与，再全部相或。没有选中任何一路时输出 0
module ohmux #(
    parameter int N = 4,
    parameter int W = 8
) (
    input  logic [N-1:0]        hot,
    input  logic [N-1:0][W-1:0] d,              // 二维的向量：d[i] 是第 i 路的 W 位
    output logic [W-1:0]        y
);
    always_comb begin
        y = '0;
        for (int i = 0; i < N; i++)             // 循环在综合时展开，次数必须是常数
            y = y | ({W{hot[i]}} & d[i]);
    end
endmodule
