// 写错的版本：没有复位。仿真一开始 q 是 x，而 x + 1 还是 x，永远数不起来。
module counter #(
    parameter int W = 4
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         en,
    output logic [W-1:0] q
);
    always_ff @(posedge clk) begin
        if (en) q <= q + 1'b1;
    end
endmodule
