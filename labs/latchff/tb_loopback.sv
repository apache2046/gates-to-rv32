// loopback 的测试台：给宽窄不同的时钟脉冲，数一数两个输出各翻了几次
`timescale 1ns/1ps
module tb_loopback;
    logic clk = 0, rst = 1;
    wire  q_latch, q_ff;
    int   n_latch, n_ff, bad = 0;

    loopback dut (.clk(clk), .rst(rst), .q_latch(q_latch), .q_ff(q_ff));

    always @(q_latch) n_latch++;
    always @(q_ff)    n_ff++;

    initial begin
        $dumpfile("build/loopback.vcd");
        $dumpvars(0, tb_loopback);
        #20 clk = 1; #20 clk = 0; #20 rst = 0;           // 先让两个 q 都变成 0
        #20;
        $display("clk 停在 1 的时间    锁存器翻了    触发器翻了");
        for (int width = 6; width <= 30; width += 6) begin
            n_latch = 0; n_ff = 0;
            clk = 1; #(width);
            clk = 0; #20;
            $display("      %2d ns            %2d 次         %2d 次", width, n_latch, n_ff);
            if (n_ff != 1) bad++;
        end
        if (bad != 0) begin
            $display("FAIL  loopback：有 %0d 次，触发器翻转的次数不是 1", bad);
            $fatal(1);
        end
        $display("PASS  loopback：不管脉冲多宽，触发器每次都恰好翻转一次");
        $finish;
    end
endmodule
