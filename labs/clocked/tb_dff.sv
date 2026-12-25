// dff 的测试台：在各种时刻改变 d，检查两件事——
//   上升沿之后，q 等于沿到来前一刻的 d；两个上升沿之间，q 一动不动
`timescale 1ns/1ps
module tb_dff;
    logic clk = 1'b0;
    logic d, q;

    dff dut (.clk(clk), .d(d), .q(q));

    always #5 clk = ~clk;        // 每 5 ns 翻一次：周期 10 ns，上升沿在 5、15、25 … ns

    logic want;                  // 上一个沿应当采到的值
    always @(posedge clk) begin
        want = d;
        #1 check("沿刚过");
        #8 check("下一个沿快到了");
    end

    task automatic check(input string when_);
        if (q !== want) begin
            $display("FAIL  dff：%0t ns（%s），q=%b，应当是 %b", $time, when_, q, want);
            $fatal(1, "q 不是上一个时钟沿采到的值");
        end
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/dff.vcd");
        $dumpvars(0, tb_dff);
        d = 1'b0;
        #12 d = 1'b1;            // 12 ns：赶在 15 ns 的沿之前改好
        #6  d = 1'b0;            // 18 ns：两个沿之间就改回 0
        #4  d = 1'b1;            // 22 ns：冒出一个 1 ns 宽的脉冲
        #1  d = 1'b0;            // 23 ns：下一个沿（25 ns）之前又没了
        #9  d = 1'b1;            // 32 ns
        #20 d = 1'b0;            // 52 ns
        #13;
        $display("PASS  dff：每个沿采到的都是沿前一刻的 d，沿与沿之间 q 不变");
        $finish;
    end
endmodule
