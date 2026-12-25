// 只管让 cnt10 数 24 下，自己一个对错都不判：看设计里的那条断言能不能发现问题
`timescale 1ns/1ps
module tb_cnt10;
    logic       clk = 1'b0, rst = 1'b1, en = 1'b0;
    logic [3:0] q;
    logic       carry;

    cnt10 dut (.*);

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/cnt10.vcd");
        $dumpvars(0, tb_cnt10);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0; en = 1'b1;
        repeat (24) @(negedge clk);
        $display("PASS  cnt10：数了 24 下，测试台走到了最后");
        $finish;
    end
endmodule
