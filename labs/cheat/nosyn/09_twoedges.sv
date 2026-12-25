// 没有两个沿都存数的触发器。要么用两倍频率的时钟，要么用上升沿、下降沿各一只
// Yosys：报错
module t (
    input  logic       clk,
    input  logic       en,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    always_ff @(posedge clk or negedge clk) y <= a;
endmodule
