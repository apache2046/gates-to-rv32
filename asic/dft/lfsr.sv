// 线性反馈移位寄存器（LFSR）：每个周期移一位，移进来的是几个抽头的异或。
// 抽头选得对，它会把“全 0”以外的所有状态各走一遍再重复，看上去像随机数，其实每次都一样
module lfsr #(
    parameter int           W    = 16,
    parameter logic [W-1:0] TAPS = 16'hD008        // x^16 + x^15 + x^13 + x^4 + 1
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         en,
    output logic [W-1:0] q
);
    always_ff @(posedge clk) begin
        if (rst)     q <= {{(W - 1){1'b0}}, 1'b1};          // 不能从全 0 出发：0 异或 0 永远是 0
        else if (en) q <= {q[W-2:0], ^(q & TAPS)};
    end
endmodule
