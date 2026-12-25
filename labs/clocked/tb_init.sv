// 只看，不判：一个只有初值、没有复位的计数器，第一个时钟沿之前是几，数 3 个周期之后是几（make init）
`timescale 1ns/1ps
module tb_init;
    logic       clk = 1'b0;
    logic       en  = 1'b0;
    logic [3:0] q;

    counter dut (.clk(clk), .rst(1'b0), .en(en), .q(q));

    always #5 clk = ~clk;

    initial begin
        #1 $write("第一个沿之前 q = %0d，", q);
        @(negedge clk); en = 1'b1;
        repeat (3) @(negedge clk);
        $display("数 3 个周期之后 q = %0d", q);
        $finish(0);
    end
endmodule
