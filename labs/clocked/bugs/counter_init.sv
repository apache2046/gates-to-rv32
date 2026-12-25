// W 位计数器：不用复位，靠初值从 9 开始
module counter #(
    parameter int W = 4
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         en,
    output logic [W-1:0] q
);
    logic unused_rst;
    assign unused_rst = rst;

    initial q = W'(9);
    always_ff @(posedge clk) begin
        if (en) q <= q + 1'b1;
    end
endmodule
