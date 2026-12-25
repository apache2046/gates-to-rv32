// 源代码和它综合出来的网表并排跑，每个周期比一次
`timescale 1ns/1ps
module tb_sop;
    logic               clk = 1'b0;
    logic signed [15:0] a = 0, b = 0, c = 0, d = 0;
    logic signed [31:0] y_rtl, y_net;
    sop     rtl (.clk, .a, .b, .c, .d, .y(y_rtl));
    sop_net net (.clk, .a, .b, .c, .d, .y(y_net));
    always #5 clk = ~clk;
    initial begin
        for (int i = 0; i < 1000; i++) begin
            @(negedge clk);
            if (i > 3 && y_net !== y_rtl) begin
                $display("FAIL  第 %0d 个周期：源代码是 %h，网表是 %h", i, y_rtl, y_net);
                $fatal(1);
            end
            {a, b, c, d} = {$random, $random};
        end
        $display("PASS  一千个周期，源代码和网表处处相同");
        $finish;
    end
endmodule
