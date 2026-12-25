// “从波形反推代码”的测试台：每题三种写法接同样的输入，一次全部录下来。只看，不判
`timescale 1ns/1ps
module tb_rev;
    logic clk = 1'b0;
    always #5 clk = ~clk;

    // 第一题
    logic d, y1a, y1b, y1c;
    rev1a u1a (.clk(clk), .d(d), .y(y1a));
    rev1b u1b (.clk(clk), .d(d), .y(y1b));
    rev1c u1c (.clk(clk), .d(d), .y(y1c));

    // 第二题
    logic       rst, en;
    logic [3:0] q2a, q2b, q2c;
    rev2a u2a (.clk(clk), .rst(rst), .en(en), .q(q2a));
    rev2b u2b (.clk(clk), .rst(rst), .en(en), .q(q2b));
    rev2c u2c (.clk(clk), .rst(rst), .en(en), .q(q2c));

    // 第三题
    logic       rst3;
    logic [7:0] x3a, y3a, x3b, y3b, x3c, y3c;
    rev3a u3a (.clk(clk), .rst(rst3), .x(x3a), .y(y3a));
    rev3b u3b (.clk(clk), .rst(rst3), .x(x3b), .y(y3b));
    rev3c u3c (.clk(clk), .rst(rst3), .x(x3c), .y(y3c));

    // 输入一律在下降沿改
    initial begin
        d = 1'b0;
        repeat (2) @(negedge clk);
        d = 1'b1; repeat (3) @(negedge clk);
        d = 1'b0; repeat (2) @(negedge clk);
        d = 1'b1; @(negedge clk);
        d = 1'b0;
    end

    initial begin
        rst = 1'b1; en = 1'b1; @(negedge clk);              // 三种写法都清成 0
        rst = 1'b0;            repeat (3) @(negedge clk);   // 数到 3
        rst = 1'b1; en = 1'b0; @(negedge clk);              // 复位，但 en 是 0
        $display("第二题：rst = 1、en = 0 的那个沿之后，a = %0d，b = %0d，c = %0d", q2a, q2b, q2c);
        rst = 1'b0; en = 1'b1; repeat (2) @(negedge clk);
        rst = 1'b1;            @(negedge clk);              // 复位，en 是 1
        rst = 1'b0;
    end

    initial begin
        rst3 = 1'b1; @(negedge clk);
        rst3 = 1'b0; repeat (7) @(negedge clk);
        $display("第三题：7 个周期之后，a 的 y = %0d，b 的 y = %0d，c 的 y = %0d", y3a, y3b, y3c);
    end

    initial begin
        $dumpfile("build/rev.vcd");
        $dumpvars(0, tb_rev);
        #110 $finish;
    end
endmodule
