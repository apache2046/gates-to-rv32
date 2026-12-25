// 十进制计数器：en 为 1 时每个周期加一，数到头之后回到 0
module cnt10 (
    input  logic       clk,
    input  logic       rst,
    input  logic       en,
    output logic [3:0] q,
    output logic       carry        // 正停在最后一个数上，而且这个周期要往前数：给下一位用的进位
);
    assign carry = en && (q == 4'd10);

    always_ff @(posedge clk) begin
        if (rst)     q <= 4'd0;
        else if (en) q <= carry ? 4'd0 : q + 4'd1;
    end

    // 规矩：q 永远不超过 9
    always @(posedge clk)
        if (!rst) a_range: assert (q <= 4'd9);
endmodule
