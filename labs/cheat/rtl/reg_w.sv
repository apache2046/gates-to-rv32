// W 位寄存器：最小的一个完整模块
module reg_w #(
    parameter int W = 8                         // 参数：每个实例可以给不同的值
) (
    input  logic         clk,                   // 端口：方向、类型、位宽、名字
    input  logic [W-1:0] d,
    output logic [W-1:0] q
);
    always_ff @(posedge clk) q <= d;
endmodule
