// 专用的求和电路：结果对不对，用了几个周期
`timescale 1ns/1ps
module tb_sum_fixed;
    logic       clk = 1'b0, rst = 1'b1;
    logic       done;
    logic [7:0] sum;
    int         n = 0;

    sum_fixed dut (.*);
    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/sum_fixed.vcd");
        $dumpvars(0, tb_sum_fixed);
        repeat (2) @(negedge clk);
        rst = 1'b0;
        while (!done && n < 100) begin
            @(posedge clk);
            #1;
            n++;
            @(negedge clk);
        end
        if (sum !== 8'd55 || n != 10) $fatal(1, "用了 %0d 个周期，和是 %0d，应当是 10 个周期、55", n, sum);
        $display("PASS  sum_fixed：%0d 个周期，和是 %0d", n, sum);
        $finish;
    end
endmodule
