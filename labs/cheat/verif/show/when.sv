// 同一个时钟沿上，三种打印各看到什么：q <= q + 1，沿之前 q = 0
`timescale 1ns/1ps
module show_when;
    logic       clk = 1'b0;
    logic [3:0] q   = 4'd0;
    always #5 clk = ~clk;
    always @(posedge clk) q <= q + 4'd1;

    initial begin
        $monitor("$monitor\t%0d ns 打印 q = %0d\t登记一次，以后 q 一变就打印一行，也在这一刻的最后", $time, q);
        @(posedge clk);
        $display("$display\t%0d ns 打印 q = %0d\t走到这一句就打印。<= 还没有生效，所以是旧值", $time, q);
        $strobe("$strobe\t%0d ns 打印 q = %0d\t等这一刻的事全做完再打印，是新值", $time, q);
        #1;
        $display("#1 $display\t%0d ns 打印 q = %0d\t沿过后 1 ns 再打印，也是新值。最不容易弄错的办法", $time, q);
        $monitoroff;
        $finish(0);
    end
endmodule
