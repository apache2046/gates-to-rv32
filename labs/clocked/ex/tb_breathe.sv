// breathe 的测试台（W = 4，一圈 16 个周期）：数每一圈里灯亮了几个周期，
// 应当依次是 0、1、… 15、14、… 1、0、1 …
`timescale 1ns/1ps
module tb_breathe;
    logic clk = 1'b0;
    logic rst, led;

    breathe #(.W(4)) dut (.clk(clk), .rst(rst), .led(led));

    always #5 clk = ~clk;

    int high, want = 0, dir = 1;
    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/breathe.vcd");
        $dumpvars(0, tb_breathe);
        rst = 1'b1;
        @(negedge clk); rst = 1'b0;
        for (int k = 0; k < 75; k++) begin
            high = 0;
            repeat (16) begin
                @(negedge clk);
                if (led === 1'b1) high++;
            end
            if (high != want) begin
                $display("FAIL  breathe：第 %0d 圈亮了 %0d 个周期，应当是 %0d", k, high, want);
                $fatal(1, "亮度没有一格一格地走");
            end
            if (want == 15) dir = -1;
            if (want == 0)  dir = 1;
            want += dir;
        end
        $display("PASS  breathe：75 圈，亮度从 0 到 15 来回走了两趟半");
        $finish;
    end
endmodule
