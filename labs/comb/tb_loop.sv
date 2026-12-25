// 组合环：en 先为 0，5 ns 后变成 1，13 ns 后再变回 0
`timescale 1ns/1ps
module tb_loop;
    logic en, y;

    loop dut (.en(en), .y(y));

    initial begin
        $dumpfile("build/loop.vcd");
        $dumpvars(0, tb_loop);
        en = 1'b0;
        #5 $display("en=%b  y=%b", en, y);
        en = 1'b1;
        #8 en = 1'b0;
        #5 $display("en=%b  y=%b", en, y);
        $finish;
    end
endmodule
