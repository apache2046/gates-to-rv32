// 同一个时刻里，各处的打印分别看到什么。5 ns 有一个时钟上升沿，q 从 7 变成 8
`timescale 1ns/1ns
module tb_regions;
    logic       clk = 1'b0;
    logic [3:0] q   = 4'd7;

    always_ff @(posedge clk) q <= q + 4'd1;

    always @(posedge clk) begin
        $display("%0t ns  q = %0d   $display", $time, q);
        $strobe ("%0t ns  q = %0d   $strobe", $time, q);
    end

    always @(q) $display("%0t ns  q = %0d   always @(q) 被叫醒", $time, q);

    initial begin
        $monitor("%0t ns  q = %0d   $monitor", $time, q);
        #5 clk = 1'b1;
        $display("%0t ns  q = %0d   clk = 1 的下一行", $time, q);
        #0;
        $display("%0t ns  q = %0d   #0 之后", $time, q);
        #1;
        $display("%0t ns  q = %0d   #1 之后", $time, q);
        $finish(0);
    end
endmodule
