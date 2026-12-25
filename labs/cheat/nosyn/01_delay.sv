// 延时被悄悄丢掉：综合出来的加法器和没写 #3 一样。真实的延迟由元件和连线决定
// Yosys：收下
module t (
    input  logic       clk,
    input  logic       en,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    assign #3 y = a + b;
endmodule
