// 片内不要用高阻：FPGA 和大多数标准单元工艺里没有片内三态，改用选择器
// Yosys：警告
module t (
    input  logic       clk,
    input  logic       en,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    assign y = en ? a : 8'bz;
endmodule
