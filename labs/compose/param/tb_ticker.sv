// 分频数直接写成 25e6 / 115200，它不是整数。数一数 2170 个周期里来了几个 tick
`timescale 1ns/1ps
module tb_ticker;
    logic clk = 1'b0, rst = 1'b1, tick;
    int   n = 0;

    ticker #(.DIV(25e6 / 115200)) dut (.clk, .rst, .tick);

    always #5 clk = ~clk;

    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        repeat (2170) begin
            @(posedge clk);
            #1 if (tick) n++;
        end
        if (n != 10) $fatal(1, "FAIL  ticker：2170 个周期里来了 %0d 个 tick，应当是 10 个", n);
        $display("PASS  ticker：2170 个周期里来了 %0d 个 tick", n);
        $finish;
    end
endmodule
