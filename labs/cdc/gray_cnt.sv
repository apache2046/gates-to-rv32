// 计数器，同时给出二进制和格雷码两种读数。
// 二进制的留在本时钟域里用；要送去别的时钟域的是格雷码：每加一次 1，它只有一位在变。
module gray_cnt #(
    parameter int W = 4
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         inc,
    output logic [W-1:0] bin,
    output logic [W-1:0] gray               // 直接来自触发器，后面可以接同步器
);
    logic [W-1:0] bin_next;
    assign bin_next = bin + W'(inc);

    always_ff @(posedge clk) begin
        if (rst) begin
            bin  <= '0;
            gray <= '0;
        end else begin
            bin  <= bin_next;
            gray <= bin_next ^ (bin_next >> 1);     // 二进制 → Gray：和右移一位的自己异或
        end
    end

`ifdef FORMAL
    // “一位一位分别过同步器也不会出错”，靠的就是这两条（make fv-gray）
    logic past_valid = 1'b0;
    always_ff @(posedge clk) past_valid <= 1'b1;
    always @(posedge clk) if (!past_valid) assume (rst);

    always @(posedge clk) begin
        if (past_valid && !$past(rst) && !rst) begin
            a_code:   assert (gray == (bin ^ (bin >> 1)));              // gray 始终是 bin 的格雷码
            a_onebit: assert ($countones(gray ^ $past(gray)) <= 1);     // 相邻两个周期最多差一位
        end
    end
`endif
endmodule
