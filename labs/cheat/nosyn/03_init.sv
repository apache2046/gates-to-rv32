// 初值当作上电时的值。FPGA 认；做成芯片没有这回事，要靠复位
// Yosys：收下
module t (
    input  logic       clk,
    input  logic       en,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    logic [7:0] q = 8'h55;
    always_ff @(posedge clk) if (en) q <= a;
    assign y = q;
endmodule
