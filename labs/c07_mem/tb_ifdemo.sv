// 发送方送 1、2、3 …，接收方隔一拍收一个：20 拍之后应当收了 10 个，和是 55。
`timescale 1ns/1ps
module tb_ifdemo;
    logic        clk = 1'b0, rst = 1'b1;
    logic [15:0] sum;

    ifdemo dut (.*);

    always #5 clk = ~clk;

    initial begin
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        repeat (20) @(posedge clk);
        #1;
        $display("20 拍之后 sum = %0d（1 + 2 + … + 10 = 55）", sum);
        if (sum !== 16'd55) $fatal(1, "tb_ifdemo：和不对");
        $display("PASS  ifdemo");
        $finish;
    end
endmodule
