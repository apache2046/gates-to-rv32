// 穷举 a、b、s 的 0 / 1 / x / z，一共 64 种组合，印出每种运算的结果。
// 网页里“四种取值的运算表”用的就是这份输出（make table4）
`timescale 1ns/1ps
module tb_table4;
    localparam logic [3:0] VALS = {1'bz, 1'bx, 1'b1, 1'b0};     // VALS[0] = 0，[1] = 1，[2] = x，[3] = z
    logic  a, b, s;
    string if_y, eq_y;

    initial begin
        for (int i = 0; i < 4; i++)
            for (int j = 0; j < 4; j++)
                for (int k = 0; k < 4; k++) begin
                    a = VALS[i]; b = VALS[j]; s = VALS[k];
                    #1;
                    if (a == b) eq_y = "1"; else eq_y = "0";    // if 只认 1，别的一律走 else
                    $display("T %b %b %b | %b %b %b %b %b %b %b %b %b %s", a, b, s,
                             a & b, a | b, a ^ b, ~a, a && b, a || b, a == b, a === b, s ? a : b, eq_y);
                end
        $finish;
    end
endmodule
