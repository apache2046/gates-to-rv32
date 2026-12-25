// 独热选择器：hot 的哪一位为 1，就把哪一路送出去。hot 全 0 时输出 0
module ohmux #(
    parameter int N = 4,            // 几路
    parameter int W = 8             // 每路几位
) (
    input  logic [N-1:0][W-1:0] d,
    input  logic [N-1:0]        hot,
    output logic [W-1:0]        y
);
    always_comb begin
        y = '0;
        // {W{hot[i]}} 把一位复制成 W 位：全 1 放行，全 0 挡住。最后全部“或”到一起
        for (int i = 0; i < N; i++) y = y | ({W{hot[i]}} & d[i]);
    end
endmodule
