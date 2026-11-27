// y 应当是 a & b。先让 a = 1、b = 0，再只把 b 变成 1。
`timescale 1ns/1ps
module tb_sens;
    logic a, b, y;

    sens dut (.*);

    initial begin
        a = 1'b0; b = 1'b0; #1;
        a = 1'b1;           #1;
        $display("a = 1，b = 0：y = %b", y);
        b = 1'b1;           #1;
        $display("a = 1，b = 1：y = %b（应当是 1）", y);
        if (y !== 1'b1) $fatal(1, "tb_sens：b 变了，y 没有跟着变");
        $display("PASS  sens");
        $finish;
    end
endmodule
