// refund 的测试台：随机投币、随机按退币键，用一个整数 owed 记账
`timescale 1ns/1ps
module tb_refund;
    logic clk = 1'b0;
    logic rst, coin5, coin10, cancel, vend, change, refund5, refund10;
    int   owed = 0, bad = 0, cancels = 0, gap = 0;
    logic [3:0] got, want;              // {vend, change, refund5, refund10}

    refund dut (.clk, .rst, .coin5, .coin10, .cancel, .vend, .change, .refund5, .refund10);

    always #5 clk = ~clk;

    assign got = {vend, change, refund5, refund10};

    // 走一个周期：c 是硬币（0、5、10），k 是退币键
    task automatic step(input int c, input logic k);
        @(negedge clk);
        coin5 = (c == 5); coin10 = (c == 10); cancel = k;
        @(posedge clk); #1;
        want = 4'b0000;
        if (c != 0) begin                       // 投了币：收钱，cancel 不算
            owed += c;
            if (owed >= 15) begin
                want[3] = 1'b1;
                want[2] = (owed == 20);
                owed = 0;
            end
        end else if (k) begin                   // 没有投币，按了退币键：有多少退多少
            want[1] = (owed == 5);
            want[0] = (owed == 10);
            if (owed != 0) cancels++;
            owed = 0;
        end
        if (got !== want) begin
            if (bad < 4)
                $display("  %0t ns：投 %0d 角，cancel=%b 之后 {vend,change,refund5,refund10}=%b，应当是 %b",
                         $time, c, k, got, want);
            bad++;
        end
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/refund.vcd");
        $dumpvars(0, tb_refund);
        rst = 1'b1; coin5 = 1'b0; coin10 = 1'b0; cancel = 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        step(5, 0);  step(0, 1); step(0, 0);            // 投 5 角，反悔
        step(10, 0); step(0, 1); step(5, 0);            // 投 1 元，反悔；退币的同时下一位投了 5 角
        step(10, 1); step(0, 1); step(0, 0);            // 投币和按键同时来；出货时按键没有用
        repeat (6000) begin
            if (gap > 0) begin
                gap--;
                step(0, ($urandom_range(0, 5) == 0));
            end else begin
                step($urandom_range(0, 1) ? 10 : 5, ($urandom_range(0, 5) == 0));
                gap = $urandom_range(0, 3);
            end
        end
        if (bad != 0) begin
            $display("FAIL  refund：有 %0d 个周期不对", bad);
            $fatal(1);
        end
        $display("PASS  refund：6009 个周期全部正确，其中真正退了钱的有 %0d 次", cancels);
        $finish;
    end
endmodule
