// W 位计数器：en 为 1 的周期加 1，其余时候保持不变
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

    always_ff @(posedge clk) begin
        if (en) q <= q + 1'b1;
    end
endmodule
