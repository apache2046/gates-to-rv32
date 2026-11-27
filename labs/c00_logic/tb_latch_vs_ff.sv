`timescale 1ns/1ps
module tb_latch_vs_ff;
    logic d = 0, clk = 0;
    wire  q_latch, q_ff;
    int   errors = 0, n_latch = 0, n_ff = 0;

    latch_vs_ff dut (.*);

    // 时钟：周期 40 ns，上升沿在 20、60、100、140 ns
    initial forever #20 clk = ~clk;

    always @(q_latch) if ($time > 25) n_latch++;
    always @(q_ff)    if ($time > 25) n_ff++;

    task automatic at(input int t, input logic want_latch, input logic want_ff);
        #(t - $time);
        if (q_latch !== want_latch || q_ff !== want_ff) begin
            $display("FAIL t=%0d：q_latch=%b q_ff=%b，应为 %b %b", t, q_latch, q_ff, want_latch, want_ff);
            errors++;
        end
    endtask

    // d 的变化：有的落在 clk 为 1 的时候，有的落在 clk 为 0 的时候
    initial begin
        #8   d = 1;         // 第一个上升沿之前
        #18  d = 0;         // 26 ns：clk 为 1
        #7   d = 1;         // 33 ns：clk 为 1
        #15  d = 0;         // 48 ns：clk 为 0
        #20  d = 1;         // 68 ns：clk 为 1
        #7   d = 0;         // 75 ns：clk 为 1 —— 一个只有 7 ns 宽的脉冲
        #15  d = 1;         // 90 ns：clk 为 0
        #20  d = 0;         // 110 ns：clk 为 1
        #20  d = 1;         // 130 ns：clk 为 0
    end

    initial begin
        $dumpfile("build/latch_vs_ff.vcd");
        $dumpvars(0, tb_latch_vs_ff);
        //      时刻  锁存器 触发器
        at( 25,  1, 1);     // 20 ns 的沿：两者都拿到 1
        at( 31,  0, 1);     // clk 为 1 时 d 变了：锁存器跟着变，触发器不动
        at( 38,  1, 1);
        at( 55,  1, 1);     // clk 为 0 时 d 变了：两者都不动
        at( 66,  0, 0);     // 60 ns 的沿：触发器拿到 0
        at( 73,  1, 0);     // 那个 7 ns 的脉冲：锁存器看见了
        at( 85,  0, 0);     //                   触发器从头到尾没看见
        at( 95,  0, 0);
        at(106,  1, 1);     // 100 ns 的沿
        at(116,  0, 1);
        at(135,  0, 1);
        at(150,  1, 1);     // 140 ns 的沿
        #10;
        if (errors != 0) $fatal(1, "latch_vs_ff：%0d 处不符", errors);
        $display("PASS  latch_vs_ff：同样的 d 和 clk，锁存器的输出变了 %0d 次，触发器只变了 %0d 次（每次都在上升沿）", n_latch, n_ff);
        $finish;
    end
endmodule
