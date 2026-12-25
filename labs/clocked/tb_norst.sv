// 只看，不判：复位拉高了一个周期，但设计里没有用它，看计数器数出什么（make norst）
`timescale 1ns/1ps
module tb_norst;
    logic       clk = 1'b0;
    logic       rst, en;
    logic [3:0] q;

    counter #(.W(4)) dut (.clk(clk), .rst(rst), .en(en), .q(q));

    always #5 clk = ~clk;

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/norst.vcd");
        $dumpvars(0, tb_norst);
        rst = 1'b1; en = 1'b0;
        @(negedge clk); rst = 1'b0; en = 1'b1;
        repeat (6) @(negedge clk);
        $display("数了 6 个周期之后，%0t ns：q = %b", $time, q);
        $finish;
    end
endmodule
