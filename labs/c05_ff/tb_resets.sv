`timescale 1ns/1ps
module tb_resets;
    logic clk = 1'b0;
    logic rst, d, q_sync, q_async;

    resets dut (.*);

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/resets.vcd");
        $dumpvars(0, tb_resets);
        rst = 1'b0; d = 1'b1;
        @(posedge clk); #1;                       // 6 ns：两只触发器都记下了 1
        if (q_sync !== 1'b1 || q_async !== 1'b1) $fatal(1, "没有采到 d");
        #6 rst = 1'b1;                            // 12 ns：在两个时钟沿之间拉高复位
        #1;
        if (q_async !== 1'b0) $fatal(1, "异步复位应当立刻生效");
        if (q_sync  !== 1'b1) $fatal(1, "同步复位要等到下一个时钟沿");
        @(posedge clk); #1;                       // 16 ns
        if (q_sync !== 1'b0) $fatal(1, "同步复位在时钟沿应当生效");
        #6 rst = 1'b0;                            // 22 ns：撤掉复位
        @(posedge clk); #1;
        if (q_sync !== 1'b1 || q_async !== 1'b1) $fatal(1, "复位撤掉后应当重新采到 d");
        #8;
        $display("PASS  resets");
        $finish;
    end
endmodule
