`timescale 1ns/1ps
module tb_fulladd;
    logic a, b, cin, sum, cout;

    fulladd dut (.*);

    initial begin
        $dumpfile("build/fulladd.vcd");
        $dumpvars(0, tb_fulladd);
        $display(" a b cin | cout sum");
        for (int i = 0; i < 8; i++) begin
            {a, b, cin} = i[2:0]; #10;
            $display(" %b %b  %b  |   %b   %b", a, b, cin, cout, sum);
            // 三个 1 位数相加，和最多是 3，正好用 2 位表示
            if ({cout, sum} !== 2'(a + b + cin)) $fatal(1, "全加器结果不对");
        end
        $display("PASS  fulladd");
        $finish;
    end
endmodule
