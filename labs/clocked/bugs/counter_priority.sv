// W 位计数器：复位时清零，en 为 1 的周期加 1，其余时候保持不变
module counter #(
    parameter int W = 4
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         en,
    output logic [W-1:0] q
);
    always_ff @(posedge clk) begin
        if (en) begin
            if (rst) q <= '0;
            else     q <= q + 1'b1;
        end
    end
endmodule
