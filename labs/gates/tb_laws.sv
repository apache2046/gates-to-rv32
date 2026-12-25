// 布尔代数的常用定律：每条都把 8 种输入试一遍。想验证自己的式子，照样子加一行
`timescale 1ns/1ps
`include "law.svh"
module tb_laws;
    logic a, b, c;
    int   miss, total = 0, bad = 0;

    initial begin
        `LAW(a & 1'b1, a)
        `LAW(a | 1'b0, a)
        `LAW(a & 1'b0, 1'b0)
        `LAW(a | 1'b1, 1'b1)
        `LAW(a & a, a)
        `LAW(a | a, a)
        `LAW(a & ~a, 1'b0)
        `LAW(a | ~a, 1'b1)
        `LAW(~(~a), a)
        `LAW(a & (b | c), (a & b) | (a & c))
        `LAW(a | (b & c), (a | b) & (a | c))
        `LAW(a | (a & b), a)
        `LAW(a & (a | b), a)
        `LAW((a & b) | (a & ~b), a)
        `LAW((a | b) & (a | ~b), a)
        `LAW(a | (~a & b), a | b)
        `LAW(a & (~a | b), a & b)
        `LAW(~(a & b), ~a | ~b)
        `LAW(~(a | b), ~a & ~b)
        `LAW(a ^ b, (a & ~b) | (~a & b))
        if (bad != 0) begin
            $display("FAIL  laws：%0d 条里有 %0d 条不成立", total, bad);
            $fatal(1);
        end
        $display("PASS  laws：%0d 条全部成立", total);
        $finish;
    end
endmodule
