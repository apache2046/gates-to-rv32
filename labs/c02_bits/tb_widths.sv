`timescale 1ns/1ps
module tb_widths;
    logic [3:0] a, b;
    logic [3:0] sum4, avg_bad, avg_ok, srl, sra;
    logic [4:0] sum5;
    logic       lt_u, lt_s;
    logic [7:0] zext, sext;

    widths dut (.*);

    task automatic show(input logic [3:0] ta, input logic [3:0] tb);
        a = ta; b = tb; #10;
        $display("a=%b b=%b | sum4=%2d sum5=%2d | avg_bad=%2d avg_ok=%2d | a<b 无符号=%b 有符号=%b | a>>1=%b a>>>1=%b | zext=%b sext=%b",
                 a, b, sum4, sum5, avg_bad, avg_ok, lt_u, lt_s, srl, sra, zext, sext);
    endtask

    initial begin
        $dumpfile("build/widths.vcd");
        $dumpvars(0, tb_widths);
        show(4'd3,  4'd5);
        show(4'd9,  4'd9);       // 9 + 9 = 18：超出 4 位
        show(4'd12, 4'd2);       // 1100：无符号是 12，有符号是 -4
        show(4'd15, 4'd1);       // 1111：无符号是 15，有符号是 -1

        // 逐项核对第二组（a=9 b=9）与第三组（a=12 b=2）
        a = 4'd9; b = 4'd9; #10;
        if (sum4 !== 4'd2 || sum5 !== 5'd18)       $fatal(1, "加法位宽");
        if (avg_bad !== 4'd1 || avg_ok !== 4'd9)   $fatal(1, "平均值");
        a = 4'd12; b = 4'd2; #10;
        if (lt_u !== 1'b0 || lt_s !== 1'b1)        $fatal(1, "比较");
        if (srl !== 4'b0110 || sra !== 4'b1110)    $fatal(1, "右移");
        if (zext !== 8'b0000_1100 || sext !== 8'b1111_1100) $fatal(1, "扩展");
        $display("PASS  widths");
        $finish;
    end
endmodule
