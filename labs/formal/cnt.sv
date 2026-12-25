// 数到 9 再回 0 的计数器，给归纳做的小白鼠。要证明的只有一句话：q 永远到不了 15。
//   HOLD = 1     多一个使能 en，en 为 0 时停在原地
//   SAFE = 1     回到 0 的条件写成“不小于 9”，而不是“正好等于 9”
module cnt #(
    parameter bit HOLD = 1'b0,
    parameter bit SAFE = 1'b0
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       en,
    output logic [3:0] q
);
    logic wrap;
    assign wrap = SAFE ? (q >= 4'd9) : (q == 4'd9);

    always_ff @(posedge clk) begin
        if (rst)              q <= 4'd0;
        else if (en || !HOLD) q <= wrap ? 4'd0 : q + 4'd1;
    end

`ifdef FORMAL
    logic first;
    initial first = 1'b1;
    always @(posedge clk) begin
        first <= 1'b0;
        if (first) assume (rst);
        if (!first) begin
            a_not15: assert (q != 4'd15);
`ifdef INVARIANT
            i_range: assert (q <= 4'd9);          // 不变式：真正到得了的状态都满足它
`endif
        end
    end
`endif
endmodule
