// 补一条更强的性质：“走不到 12”归纳不出来，“永远不超过 9”可以
module trick_invariant (input logic clk, rst, en);
    logic [3:0] cnt = 4'd0;
    always_ff @(posedge clk) begin
        if (rst)     cnt <= 4'd0;
        else if (en) cnt <= (cnt == 4'd9) ? 4'd0 : cnt + 4'd1;
    end
    always_ff @(posedge clk) assert (cnt != 4'd12);
`ifdef FIX
    always_ff @(posedge clk) assert (cnt <= 4'd9);
`endif
endmodule
