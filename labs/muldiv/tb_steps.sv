`timescale 1ns/1ps
// 把除法器里每一步的余数打印出来看。编译时用 -DDIV=模块名 选 div_restoring 或 div_nonrest
`ifndef DIV
`define DIV div_restoring
`endif
`define STR(x) `"x`"

module tb_steps;
    logic [7:0] a, b, q, r;
    int         was, now, cur;
    bit         owes;                       // 不恢复的那一种：余数可能是负的

    `DIV #(.N(8)) dut (.a(a), .b(b), .q(q), .r(r));

    function automatic int left(input int i);
        left = owes ? int'($signed(dut.rem[i])) : int'(dut.rem[i]);
    endfunction

    initial begin
        owes = (`STR(`DIV) == "div_nonrest");
        if (!$value$plusargs("a=%d", a)) a = 8'd200;
        if (!$value$plusargs("b=%d", b)) b = 8'd7;
        #1;
        $display("  %0d ÷ %0d，被除数写成二进制是 %b", a, b, a);
        $display("  步   落下    左移一位，加上落下的     这一步        商   剩下");
        for (int i = 7; i >= 0; i--) begin
            was = left(i + 1);
            now = left(i);
            cur = 2 * was + int'(a[i]);
            $write("  %0d      %b      %3d × 2 + %b = %3d      ", 8 - i, a[i], was, a[i], cur);
            if (owes && was < 0)      $write("加 %0d       ", b);
            else if (owes || q[i])    $write("减 %0d       ", b);
            else                      $write("不够，不减 ");
            $display("   %b    %3d", q[i], now);
        end
        if (left(0) < 0) $display("  最后剩下 %0d，是负的，加回 %0d", left(0), b);
        $display("  商 %b = %0d，余数 %0d", q, q, r);
        if ({8'b0, q} * {8'b0, b} + {8'b0, r} != {8'b0, a})
            $fatal(1, "FAIL  steps：商 × 除数 + 余数 ≠ 被除数");
        $finish;
    end
endmodule
