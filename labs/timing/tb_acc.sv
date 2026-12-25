// acc 的测试台：把 1 到 10 一个周期一个地送进去，之后 sum 应当停在 55
`timescale 1ns/1ps
module tb_acc;
    logic        clk = 1'b0, rst = 1'b1;
    logic [15:0] x = '0;
    logic [31:0] sum;
    int          bad = 0;

    acc dut (.clk(clk), .rst(rst), .x(x), .sum(sum));

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/acc.vcd");
        $dumpvars(0, tb_acc);
        @(negedge clk); rst = 1'b0;
        for (int i = 1; i <= 10; i++) begin
            x = 16'(i);
            @(negedge clk);
        end
        x = '0;
        $write("1 加到 10 之后，接下来的 4 个周期 sum =");
        repeat (4) begin
            $write(" %0d", sum);
            if (sum !== 32'd55) bad++;
            @(negedge clk);
        end
        $write("\n");
        if (bad != 0) begin
            $display("FAIL  acc：应当一直是 55");
            $fatal(1);
        end
        $display("PASS  acc");
        $finish;
    end
endmodule
