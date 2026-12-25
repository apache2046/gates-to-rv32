// 模 N 计数器：数到 N 就回到 0
module modn #(
    parameter int N = 10,
    parameter int W = $clog2(N)
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         en,
    output logic [W-1:0] q,
    output logic         carry
);
    logic last;
    assign last  = (q == W'(N));
    assign carry = en && last;

    always_ff @(posedge clk) begin
        if (rst)     q <= '0;
        else if (en) q <= last ? '0 : q + 1'b1;
    end
endmodule
