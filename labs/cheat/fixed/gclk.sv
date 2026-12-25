// 时钟一直走，用使能决定存不存
module gclk (
    input  logic       clk,
    input  logic       en,
    input  logic [7:0] d,
    output logic [7:0] q
);
    always_ff @(posedge clk)
        if (en) q <= d;
endmodule
