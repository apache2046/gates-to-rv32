// widths 的测试台：先把三组输入的结果排成一张表，再把 256 种输入全部核对一遍
`timescale 1ns/1ps
module tb_widths;
    logic [3:0] a, b, sum4, avg_bad, avg_ok, half_u, half_s;
    logic [4:0] sum5;
    logic       lt_u, lt_s;
    logic [7:0] wide_u, wide_s;
    int         bad = 0, avg_wrong = 0;

    widths dut (.a(a), .b(b), .sum4(sum4), .sum5(sum5), .avg_bad(avg_bad), .avg_ok(avg_ok), .lt_u(lt_u), .lt_s(lt_s),
                .half_u(half_u), .half_s(half_s), .wide_u(wide_u), .wide_s(wide_s));

    // 三组输入各跑一次，结果留着，好横着排
    string row [10], v [10];
    task automatic column(input logic [3:0] ta, input logic [3:0] tb);
        a = ta; b = tb;
        #1;
        v = '{$sformatf("%0d", sum4), $sformatf("%0d", sum5), $sformatf("%0d", avg_bad), $sformatf("%0d", avg_ok),
              $sformatf("%b", lt_u), $sformatf("%b", lt_s), $sformatf("%b", half_u), $sformatf("%b", half_s),
              $sformatf("%b", wide_u), $sformatf("%b", wide_s)};
        for (int k = 0; k < 10; k++) row[k] = {row[k], $sformatf("%13s", v[k])};
    endtask

    // 期望值用整数算，和设计的写法无关
    task automatic chk(input logic ok);
        if (!ok) bad++;
    endtask

    int ua, ub, sa, sb;
    initial begin
        row = '{"sum4   ", "sum5   ", "avg_bad", "avg_ok ", "lt_u   ", "lt_s   ", "half_u ", "half_s ", "wide_u ", "wide_s "};
        column(4'b0011, 4'b0101);
        column(4'b1001, 4'b1001);
        column(4'b1100, 4'b0010);
        $display("a, b      0011, 0101   1001, 1001   1100, 0010");
        for (int k = 0; k < 10; k++) $display("%s", row[k]);

        for (int i = 0; i < 256; i++) begin
            {a, b} = 8'(i);
            #1;
            ua = i / 16;                ub = i % 16;                    // 无符号的读法
            sa = ua < 8 ? ua : ua - 16; sb = ub < 8 ? ub : ub - 16;     // 有符号的读法
            chk(sum4 === 4'(ua + ub));
            chk(sum5 === 5'(ua + ub));
            chk(avg_ok === 4'((ua + ub) / 2));
            chk(lt_u === (ua < ub));
            chk(lt_s === (sa < sb));
            chk(half_u === 4'(ua / 2));
            chk(half_s === 4'(sa >>> 1));
            chk(wide_u === 8'(ua));
            chk(wide_s === 8'(sa));
            if (avg_bad !== 4'((ua + ub) / 2)) avg_wrong++;
        end
        $display("avg_bad 在 256 种输入里错了 %0d 种", avg_wrong);
        if (bad != 0) begin
            $display("FAIL  widths：另外九种写法里，有 %0d 次不对", bad);
            $fatal(1);
        end
        $display("PASS  widths：另外九种写法全对");
        $finish;
    end
endmodule
