// 前六个字，源代码和网表各读一遍
`timescale 1ns/1ps
module tb_short_rom;
    logic        clk = 1'b0;
    logic [10:0] a = 11'd0;
    logic [1:0]  q_rtl, q_net;
    int          bad = 0;
    short_rom     rtl (.clk, .a, .q(q_rtl));
    short_rom_net net (.clk, .a, .q(q_net));
    initial begin
        for (int i = 0; i < 6; i++) begin
            a = 11'(i);
            #5 clk = 1'b1;
            #5 clk = 1'b0;
            $display("第 %0d 个字  源代码 %b  网表 %b", i, q_rtl, q_net);
            if (q_net !== q_rtl) bad++;
        end
        if (bad != 0) begin
            $display("FAIL  六个字里坏了 %0d 个", bad);
            $fatal(1);
        end
        $display("PASS  六个字都在");
        $finish;
    end
endmodule
