// 256 种输入全部试一遍
`timescale 1ns/1ps
module tb_squares;
    logic        clk = 1'b0;
    logic [7:0]  x;
    logic [15:0] y;

    squares dut (.*);

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/squares.vcd");
        $dumpvars(0, tb_squares);
        for (int i = 0; i < 256; i++) begin
            @(negedge clk) x = 8'(i);
            @(posedge clk);
            #1 if (y !== 16'(i * i)) $fatal(1, "%0d 的平方得到 %0d，应当是 %0d", i, y, i * i);
        end
        $display("PASS  squares：256 个数全部正确");
        $finish;
    end
endmodule
