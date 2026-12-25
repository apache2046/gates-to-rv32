`timescale 1ns/1ps
// 131072 种输入全部试一遍。标准答案把操作数换成 32 位整数，按数学定义来算
module tb_addsub;
    logic [7:0] a, b, y;
    logic       sub, carry, overflow, zero, negative;
    int         errors = 0;

    addsub dut (.*);

    task automatic check(input logic [7:0] ta, input logic [7:0] tb, input logic ts);
        int         exact_u, exact_s;                       // 按无符号数、按有符号数算出来的真正结果
        logic [7:0] wy;
        logic       wc, wv;
        a = ta; b = tb; sub = ts;
        #1;
        exact_u = ts ? int'(ta) - int'(tb) : int'(ta) + int'(tb);
        exact_s = ts ? int'($signed(ta)) - int'($signed(tb)) : int'($signed(ta)) + int'($signed(tb));
        wy = exact_u[7:0];
        wc = ts ? (exact_u >= 0) : (exact_u > 255);
        wv = (exact_s > 127) || (exact_s < -128);
        if ({y, carry, overflow, zero, negative} !== {wy, wc, wv, wy == 8'd0, wy[7]}) begin
            if (errors < 4)
                $display("  %h %s %h：得到 y=%h c=%b v=%b z=%b n=%b，应当是 y=%h c=%b v=%b z=%b n=%b",
                         ta, ts ? "-" : "+", tb, y, carry, overflow, zero, negative, wy, wc, wv, wy == 8'd0, wy[7]);
            errors++;
        end
    endtask

    task automatic show(input logic [7:0] ta, input logic [7:0] tb, input logic ts);
        a = ta; b = tb; sub = ts;
        #1;
        $display("  %3d %s %3d   y=%b   无符号 %3d   有符号 %4d   carry=%b overflow=%b",
                 ta, ts ? "-" : "+", tb, y, y, $signed(y), carry, overflow);
    endtask

    initial begin
        for (int i = 0; i < 131072; i++) check(i[7:0], i[15:8], i[16]);
        if (errors != 0) $fatal(1, "FAIL  addsub：131072 种输入里有 %0d 种不对", errors);
        show(8'd100, 8'd50,  1'b0);
        show(8'd200, 8'd100, 1'b0);
        show(8'd5,   8'd7,   1'b1);
        show(8'd7,   8'd5,   1'b1);
        $display("PASS  addsub：131072 种输入全部正确");
        $finish;
    end
endmodule
