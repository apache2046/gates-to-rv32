// make law L='…' R='…' 用的测试台：两个式子由命令行传进来
`timescale 1ns/1ps
`include "law.svh"
module tb_law;
    logic a, b, c;
    int   miss, total = 0, bad = 0;

    initial begin
        `LAW(`LEFT, `RIGHT)
        if (bad != 0) begin
            $display("FAIL  这个等式不成立");
            $fatal(1);
        end
        $display("PASS  8 种输入全部相等");
        $finish;
    end
endmodule
