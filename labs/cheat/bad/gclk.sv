// 用一个信号去“关”时钟
module gclk_bad (
    input  logic       clk,
    input  logic       en,
    input  logic [7:0] d,
    output logic [7:0] q
);
    logic gclk;
    assign gclk = clk & en;

    always_ff @(posedge gclk) q <= d;
endmodule
