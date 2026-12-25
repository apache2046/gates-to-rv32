// 假设写过了头：计数器有错（数到 10 才回头），却“证明”通过。cover 能看出来
module trick_assume (input logic clk, rst, en);
    logic [3:0] cnt = 4'd0;
    always_ff @(posedge clk) begin
        if (rst)     cnt <= 4'd0;
        else if (en) cnt <= (cnt == 4'd10) ? 4'd0 : cnt + 4'd1;     // 错：应当是 9
    end
`ifndef FIX
    always_comb if (cnt >= 4'd5) assume (!en);                      // 想说“别数太快”，说成了“过 5 就停”
`endif
    always_ff @(posedge clk) assert (cnt <= 4'd9);
    always_ff @(posedge clk) cover  (cnt == 4'd9);
endmodule
