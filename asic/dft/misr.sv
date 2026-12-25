// 多输入特征寄存器（MISR）：和 LFSR 一样移位、反馈，只是每一位再异或上一位答案。
// 几千组答案一路搅进来，最后剩下 W 位的“签名”，只要和标准签名比一次
module misr #(
    parameter int           W    = 16,
    parameter logic [W-1:0] TAPS = 16'hD008
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         en,
    input  logic [W-1:0] d,
    output logic [W-1:0] q
);
    always_ff @(posedge clk) begin
        if (rst)     q <= '0;
        else if (en) q <= {q[W-2:0], ^(q & TAPS)} ^ d;
    end
endmodule
