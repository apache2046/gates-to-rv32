// 穷举 a、b、s 的 0/1/x/z 共 64 种组合，打印每个运算符的结果。
// 教程网页里的“四态运算器”所用的数据就是这份输出（make table4）。
`timescale 1ns/1ps
module tb_table4;
    localparam logic [3:0] VALS = {1'bz, 1'bx, 1'b1, 1'b0};   // VALS[0]=0 [1]=1 [2]=x [3]=z
    logic a, b, s;
    initial begin
        for (int i = 0; i < 4; i++)
            for (int j = 0; j < 4; j++)
                for (int k = 0; k < 4; k++) begin
                    a = VALS[i]; b = VALS[j]; s = VALS[k];
                    #1;
                    $display("T %b %b %b | %b %b %b %b %b %b %b %b", a, b, s,
                             a & b, a | b, a ^ b, ~a, a == b, a === b, s ? a : b, !a);
                end
        $finish;
    end
endmodule
