// 练习 updown：给 updown.sv 写一个自检测试台。它的规格写在那个文件开头的注释里。
// 裁判先用正确的设计跑你的测试台：必须 PASS；再换上 11 份各错一处的设计：每一份都必须 FAIL。
//   make ex-updown
`timescale 1ns/1ps
module tb_updown;
    logic       clk = 1'b0;
    logic       rst = 1'b1, load = 1'b0, en = 1'b0, up = 1'b0;
    logic [3:0] d = 4'd0, q;

    updown dut (.*);

    always #5 clk = ~clk;

    // 参考模型：照着规格再写一遍，但不要抄 updown.sv 的写法。用 int 来算，两头用 if 拦住
    int want = 0;

    // 走一个周期：下降沿给输入，过一个上升沿，在下一个下降沿核对
    task automatic step(input logic r, input logic l, input logic e, input logic u,
                        input logic [3:0] v);
        rst = r; load = l; en = e; up = u; d = v;
        // TODO 1：按规格更新 want
        @(negedge clk);
        // TODO 2：q 和 want 不一样，就打印 FAIL  updown：…，然后 $fatal(1)。用 !==，不要用 !=
    endtask

    initial begin
        @(negedge clk);
        step(1, 0, 0, 0, 4'd0);
        step(0, 0, 1, 1, 4'd0);
        // TODO 3：想清楚要走到哪些情形，把它们都走到。两头、几个控制信号同时为 1、什么都不做……
        $display("PASS  updown");
        $finish(0);
    end
endmodule
