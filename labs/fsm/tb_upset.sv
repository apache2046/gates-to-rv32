// 打扰实验：售货机正常工作时，把状态寄存器里的某一位强行翻转一次，看它能不能自己回到正轨。
//   make upset-vending                 拿源代码仿真
//   make upset-vending GATE=1          先综合成门，再仿真综合出来的网表
// 被测的是源代码还是网表，由 Makefile 决定。两者的状态寄存器都叫 state，但位数可以不同。
`timescale 1ns/1ps
module tb_upset;
    logic clk = 1'b0;
    logic rst, coin5, coin10, vend, change;

    vending dut (.clk, .rst, .coin5, .coin10, .vend, .change);

    localparam int W = $bits(dut.state);

    logic [W-1:0] good, flipped;
    int           bottles, wrong = 0;
    string        verdict;

    always #5 clk = ~clk;

    // 投 n 枚 1 元，每三个周期一枚；数一数这段时间里出了几瓶
    task automatic buy(input int n, output int got);
        got = 0;
        repeat (n) begin
            @(negedge clk) coin10 = 1'b1;
            @(posedge clk); #1 if (vend === 1'b1) got++;
            @(negedge clk) coin10 = 1'b0;
            repeat (2) begin
                @(posedge clk); #1 if (vend === 1'b1) got++;
            end
        end
    endtask

    initial begin
        $dumpfile("build/upset.vcd");
        $dumpvars(0, tb_upset);
        coin5 = 1'b0; coin10 = 1'b0;
        for (int k = 0; k < W; k++) begin
            rst = 1'b1;
            repeat (2) @(posedge clk);
            @(negedge clk) rst = 1'b0;
            buy(1, bottles);                            // 先投 1 元，停在“欠 10 角”的状态
            #2;
            good    = dut.state;
            flipped = good ^ (W'(1) << k);
            $deposit(dut.state, flipped);               // 把第 k 位翻过来，只此一次
            buy(20, bottles);                           // 再投 20 元，正常应当出 10 瓶；错一瓶以内算它回来了
            if (bottles == 0)      verdict = "从此卡死";
            else if (bottles > 11) verdict = "一直在多出货";
            else                   verdict = "回到了正轨";
            if (bottles == 0 || bottles > 11) wrong++;
            $display("  state 由 %b 变成 %b，再投 20 元，出货 %2d 瓶：%s", good, flipped, bottles, verdict);
        end
        if (wrong != 0) begin
            $display("FAIL  翻转 %0d 位里的任何一位，有 %0d 种情况再也回不到正轨", W, wrong);
            $fatal(1);
        end
        $display("PASS  翻转 %0d 位里的任何一位，售货机都能自己回到正轨", W);
        $finish;
    end
endmodule
