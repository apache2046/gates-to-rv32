// xhunt 的测试台：先不设宽度，展宽两次；再设成 8 个周期，展宽一次；再设回来
`timescale 1ns/1ps
module tb_xhunt;
    logic       clk = 1'b0;
    logic       rst = 1'b1, set = 1'b0, want_wide = 1'b0, trig = 1'b0;
    logic       y;
    logic [3:0] count;
    int         high;

    xhunt dut (.clk(clk), .rst(rst), .set(set), .want_wide(want_wide), .trig(trig), .y(y), .count(count));

    always #5 clk = ~clk;

    // 触发一次，数 y 高了几个周期
    task automatic pulse(input int want);
        trig = 1'b1;
        @(negedge clk);
        trig = 1'b0;
        high = 0;
        for (int i = 0; i < 12; i++) begin
            if (y === 1'b1) high++;
            else if (y !== 1'b0) high = 99;         // y 是 x：算错
            @(negedge clk);
        end
        if (high !== want) begin
            $display("FAIL  xhunt：第 %0d 次展宽，y 应当高 %0d 个周期，%s", count, want,
                     high >= 99 ? "实际上是 x" : $sformatf("实际高了 %0d 个", high));
            $fatal(1);
        end
    endtask

    task automatic choose(input logic w);
        set = 1'b1; want_wide = w;
        @(negedge clk);
        set = 1'b0;
    endtask

    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        pulse(4);
        pulse(4);
        choose(1'b1); pulse(8);
        choose(1'b0); pulse(4);
        if (count !== 4'd4) begin
            $display("FAIL  xhunt：一共触发 4 次，count = %b", count);
            $fatal(1);
        end
        $display("PASS  xhunt");
        $finish(0);
    end
endmodule
