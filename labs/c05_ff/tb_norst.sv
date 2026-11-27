// 只驱动、不检查：看一个没有复位的计数器在仿真里是什么样子（make norst）
`timescale 1ns/1ps
module tb_norst;
    logic       clk = 1'b0;
    logic       rst, en;
    logic [3:0] q;

    counter #(.W(4)) dut (.*);

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/norst.vcd");
        $dumpvars(0, tb_norst);
        rst = 1'b1; en = 1'b0;
        repeat (2) @(negedge clk);
        rst = 1'b0; en = 1'b1;
        repeat (5) @(negedge clk);
        $display("60 ns 时 q = %b", q);
        $finish;
    end
endmodule
