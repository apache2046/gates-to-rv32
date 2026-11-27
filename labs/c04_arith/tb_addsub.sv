`timescale 1ns/1ps
module tb_addsub;
    logic [7:0] a, b, y;
    logic       sub, carry, overflow, zero, negative;
    int         errors = 0;

    addsub dut (.*);

    // 参考答案：把操作数扩成足够宽的有符号整数，按数学定义来算
    task automatic check(input logic [7:0] ta, input logic [7:0] tb, input logic tsub);
        int sa, sb, exact;
        a = ta; b = tb; sub = tsub; #1;
        sa = $signed(ta);
        sb = $signed(tb);
        exact = tsub ? sa - sb : sa + sb;                 // 不会溢出的 32 位结果
        if (y !== 8'(exact)
            || overflow !== (exact > 127 || exact < -128) // 真实结果超出 8 位有符号范围
            || zero !== (8'(exact) == 8'd0)
            || negative !== y[7]
            || (tsub && carry !== (ta >= tb))             // 减法：没有借位 ⇔ a >= b（无符号）
            || (!tsub && carry !== ((int'(ta) + int'(tb)) > 255))) begin
            if (errors < 4) $display("FAIL  a=%h b=%h sub=%b  y=%h c=%b v=%b z=%b n=%b", ta, tb, tsub, y, carry, overflow, zero, negative);
            errors++;
        end
    endtask

    initial begin
        $dumpfile("build/addsub.vcd");
        $dumpvars(0, tb_addsub);
        for (int i = 0; i < (1 << 17); i++) check(i[7:0], i[15:8], i[16]);
        if (errors != 0) $fatal(1, "addsub：%0d 组不对", errors);
        // 几个值得看一眼的例子
        a = 8'd100; b = 8'd50;  sub = 0; #1; $display("100 + 50   y=%4d (有符号 %4d)  carry=%b overflow=%b", y, $signed(y), carry, overflow);
        a = 8'd200; b = 8'd100; sub = 0; #1; $display("200 + 100  y=%4d (有符号 %4d)  carry=%b overflow=%b", y, $signed(y), carry, overflow);
        a = 8'd5;   b = 8'd7;   sub = 1; #1; $display("  5 - 7    y=%4d (有符号 %4d)  carry=%b overflow=%b", y, $signed(y), carry, overflow);
        a = 8'd7;   b = 8'd5;   sub = 1; #1; $display("  7 - 5    y=%4d (有符号 %4d)  carry=%b overflow=%b", y, $signed(y), carry, overflow);
        $display("PASS  addsub：131072 种输入全部正确");
        $finish;
    end
endmodule
