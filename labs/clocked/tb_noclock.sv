// 只看，不判：放开 en，看一个没有时钟的“计数器”自己跑成什么样
`timescale 1ns/1ps
module tb_noclock;
    logic       en;
    logic [3:0] q;

    noclock dut (.en(en), .q(q));

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/noclock.vcd");
        $dumpvars(0, tb_noclock);
        en = 1'b0;
        #10 en = 1'b1;
        #20;
        $display("放开 20 ns 之后 q = %0d，还在变", q);
        $finish;
    end
    always @(q) if (en) $display("%0t ns：q = %0d", $time, q);
endmodule
