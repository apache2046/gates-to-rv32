// W 位计数器：同步复位，带使能。数到全 1 之后回到 0。
module counter #(
    parameter int W = 4
) (
    input  logic         clk,
    input  logic         rst,     // 同步复位，高有效
    input  logic         en,      // 为 1 时每拍加 1
    output logic [W-1:0] q
);
    always_ff @(posedge clk) begin
        if (rst)     q <= '0;
        else if (en) q <= q + 1'b1;
    end
endmodule
