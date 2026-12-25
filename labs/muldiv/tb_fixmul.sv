`timescale 1ns/1ps
// fixmul 的测试台：几组小数换成 Q8.8，乘完换回小数，和真正的积比。
// 误差有两个来源：小数存不准，乘完又丢了 8 位。它们有上限，超过上限就是电路错了
module tb_fixmul;
    logic [15:0] a, b, y;
    logic        ovf;
    int          bad = 0, total = 0, overflows = 0;

    fixmul dut (.a(a), .b(b), .y(y), .ovf(ovf));

    function automatic logic [15:0] to_q(input real x);     // 小数 → Q8.8：乘 256，四舍五入
        to_q = 16'($rtoi(x * 256.0 + 0.5));
    endfunction

    task automatic show(input real x, input real z);
        a = to_q(x);
        b = to_q(z);
        #1;
        $write("  %7.4f × %7.4f：%h × %h = %h，读作 %8.4f，真值 %8.4f",
               x, z, a, b, y, $itor(y) / 256.0, x * z);
        if (ovf) $display("，溢出");
        else     $display("");
    endtask

    // 逐位核对：y 是 a × b ÷ 256 的整数部分。用实数算，不和设计用同一种写法
    task automatic check(input logic [15:0] x, input logic [15:0] z);
        real exact;
        a = x; b = z;
        #1;
        exact = $itor(x) * $itor(z) / 65536.0;
        total++;
        if (ovf !== (exact >= 256.0)) bad++;
        else if (ovf) overflows++;
        else if ($itor(y) / 256.0 > exact || exact - $itor(y) / 256.0 >= 1.0 / 256.0) bad++;
    endtask

    initial begin
        show(3.25, 1.5);            // 都能用 8 位小数精确表示：结果也精确
        show(0.1, 0.1);             // 0.1 存不准，积又丢了 8 位小数
        show(20.0, 20.0);           // 400 超过 8 位整数能表示的 255
        check(16'hFFFF, 16'hFFFF);
        check(16'h0100, 16'hFFFF);
        check(16'h1000, 16'h1000);  // 16 × 16 = 256，刚好装不下
        for (int i = 0; i < 20000; i++) check(16'($urandom), 16'($urandom) >> ($urandom % 12));
        if (bad != 0) begin
            $display("FAIL  fixmul：%0d 组里错了 %0d 组", total, bad);
            $fatal(1);
        end
        $display("PASS  fixmul：%0d 组全部正确，其中 %0d 组溢出", total, overflows);
        $finish;
    end
endmodule
