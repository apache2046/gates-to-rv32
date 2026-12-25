// y 应当是 a & b。先让 a = 1、b = 0，再只把 b 变成 1
`timescale 1ns/1ps
module tb_sens;
    logic a, b, y;

    sens dut (.a(a), .b(b), .y(y));

    initial begin
        a = 1'b0; b = 1'b0; #1;
        a = 1'b1;           #1;
        $display("a = 1，b = 0：y = %b", y);
        b = 1'b1;           #1;
        $display("a = 1，b = 1：y = %b", y);
        if (y !== 1'b1) begin
            $display("FAIL  sens：b 变成 1，y 没有跟着变");
            $fatal(1);
        end
        $display("PASS  sens");
        $finish(0);
    end
endmodule
