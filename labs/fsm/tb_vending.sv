// 售货机的测试台：随机投币，用一个整数 owed 记账，每个周期和电路对一次
//   make sim-vending                 硬币之间的间隔随机，可以一枚紧接一枚
//   make sim-vending PLUS=+slow      每两枚硬币之间空三个周期
`timescale 1ns/1ps
module tb_vending;
    logic clk = 1'b0;
    logic rst, coin5, coin10, vend, change;
    int   owed = 0;                     // 参考模型：机器欠顾客多少角
    int   paid = 0, bottles = 0, given = 0, bad = 0, gap = 0;
    logic want_vend, want_change;
    logic slow;

    vending dut (.clk, .rst, .coin5, .coin10, .vend, .change);

    always #5 clk = ~clk;

    // 走一个周期。c 是这个周期投进来的硬币：0（没有投）、5 或 10 角
    task automatic step(input int c);
        @(negedge clk);
        coin5  = (c == 5);
        coin10 = (c == 10);
        @(posedge clk); #1;
        owed += c;                      // 收钱；够 15 角就出货，多出来的找回去，账清零
        want_vend   = (owed >= 15);
        want_change = (owed == 20);
        if (want_vend) owed = 0;
        if (vend !== want_vend || change !== want_change) begin
            if (bad < 4) $display("  %0t ns：vend=%b change=%b，应当是 %b 和 %b",
                                  $time, vend, change, want_vend, want_change);
            bad++;
        end
        paid += c;
        if (vend)   bottles++;
        if (change) given++;
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/vending.vcd");
        $dumpvars(0, tb_vending);
        slow = $test$plusargs("slow");
        rst = 1'b1; coin5 = 1'b0; coin10 = 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        // 三位顾客：1 元 + 5 角；1 元 + 1 元；5 角 + 5 角 + 5 角。第三位刚投完，第四位紧接着投 1 元
        step(10); step(0); step(5); step(0);
        step(10); step(0); step(10); step(0);
        step(5);  step(5); step(5);
        if (slow) step(0);
        step(10); step(0); step(5); step(0);
        repeat (5000) begin
            if (gap > 0) begin
                gap--;
                step(0);
            end else begin
                step($urandom_range(0, 1) ? 10 : 5);
                gap = slow ? 3 : $urandom_range(0, 3);
            end
        end
        if (bad != 0) begin
            $display("FAIL  vending：有 %0d 个周期不对", bad);
            $fatal(1);
        end
        $display("PASS  vending：收 %0d 角 = 卖 %0d 瓶 × 15 + 找零 %0d 次 × 5 + 还欠 %0d",
                 paid, bottles, given, owed);
        $finish;
    end
endmodule
