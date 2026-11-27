`timescale 1ns/1ps
module tb_shift2;
    logic clk = 1'b0;
    logic d, q1, q2;

    shift2 dut (.*);

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/shift2.vcd");
        $dumpvars(0, tb_shift2);
        d = 1'b0;
        repeat (2) @(posedge clk);            // 先把两级都冲成 0
        @(negedge clk) d = 1'b1;              // 送进去一个只有一拍宽的 1
        @(negedge clk) d = 1'b0;
        // 那个 1 在 25 ns 的沿进入 q1，在 35 ns 的沿进入 q2
        @(posedge clk); #1;                   // 36 ns
        if (q1 !== 1'b0 || q2 !== 1'b1) $fatal(1, "%0t：q1=%b q2=%b，期望 q1=0 q2=1", $time, q1, q2);
        @(posedge clk); #1;
        if (q1 !== 1'b0 || q2 !== 1'b0) $fatal(1, "%0t：q1=%b q2=%b，期望都回到 0", $time, q1, q2);
        #10;
        $display("PASS  shift2");
        $finish;
    end
endmodule
