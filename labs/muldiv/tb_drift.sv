`timescale 1ns/1ps
// 误差会不会越积越多：1000 个随机数，每个丢掉低 2 位，三种舍入各自的误差一路累加
module tb_drift;
    logic [15:0] x;
    logic [14:0] t, u, e;
    real         exact, st = 0.0, su = 0.0, se = 0.0;

    round3 #(.W(16), .D(2)) dut (.x(x), .trunc(t), .half_up(u), .half_even(e));

    initial begin
        $display("  累计误差，单位是一格");
        $display("  加了几个      截断   四舍五入   向偶舍入");
        for (int i = 1; i <= 1000; i++) begin
            x = 16'($urandom);
            #1;
            exact = $itor(x) / 4.0;
            st += $itor(t) - exact;
            su += $itor(u) - exact;
            se += $itor(e) - exact;
            if (i % 200 == 0) $display("  %8d  %8.2f   %8.2f   %8.2f", i, st, su, se);
        end
        if (st > -300.0 || su < 75.0 || se > 40.0 || se < -40.0) begin
            $display("FAIL  drift：和理论上的平均误差（−0.375、+0.125、0）对不上");
            $fatal(1);
        end
        $display("PASS  drift");
        $finish;
    end
endmodule
