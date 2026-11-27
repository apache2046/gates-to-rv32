// 复位之后数 5 拍，从头到尾没有碰过 set。测试台以为 mode“默认是慢速”，期望 q = 5。
`timescale 1ns/1ps
module tb_xopt;
    logic       clk = 1'b0, rst = 1'b1, set = 1'b0, fast = 1'b0;
    logic [3:0] q;

    xopt dut (.*);

    always #5 clk = ~clk;

    initial begin
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        repeat (5) @(posedge clk);
        #1;
        $display("复位后 5 拍：q = %b", q);
        if (q !== 4'd5) $fatal(1, "tb_xopt：q 不是 5");
        $display("PASS  xopt");
        $finish;
    end
endmodule
