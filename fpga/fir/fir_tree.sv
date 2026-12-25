// 加法树：先寄存乘积，再两个两个地加，每一层后面都有寄存器
module fir_tree (
    input  logic               clk, rst,
    input  logic signed [15:0] x,               // 每个周期来一个样本
    output logic signed [15:0] y
);
    logic [15:0][15:0] d;
    logic [15:0][31:0] p;                       // 十六个乘积
    logic [15:1][31:0] t;                       // 一棵树：t[1] 是总和，t[k] 下面是 t[2k] 和 t[2k+1]，t[8] – t[15] 下面是乘积
    always_ff @(posedge clk) begin
        d <= rst ? '0 : {d[14:0], x};           // 只有这一排要清零：后面的旧东西，几个周期自己就流出去了
        for (int k = 0; k < 16; k++) p[k] <= fir_pkg::tap(d[k], k);
        for (int k = 8; k < 16; k++) t[k] <= p[2 * k - 16] + p[2 * k - 15];
        for (int k = 1; k < 8; k++)  t[k] <= t[2 * k] + t[2 * k + 1];
        y <= fir_pkg::round(t[1]);
    end
endmodule
