// 模 N 计数器：0、1、… N−1、0、1 …
// carry 只在“这个周期真的要从 N−1 回到 0”时为 1，接给高一级的 en，就能一级一级串下去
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
    assign last  = (q == W'(N - 1));
    assign carry = en && last;

    always_ff @(posedge clk) begin
        if (rst)     q <= '0;
        else if (en) q <= last ? '0 : q + 1'b1;
    end
endmodule
