// x 和 y 轮流为 1，每次都在同一个沿上交接，从来没有同时为 1 过。所以 both_b 一次也不该高。
`timescale 1ns/1ps
module tb_both_cross;
    logic clk_a = 1'b0, clk_b = 1'b0, x = 1'b1, y = 1'b0, both_b;

    both_cross dut (.clk_a, .x, .y, .clk_b, .both_b);

    always #5.0  clk_a = ~clk_a;
    always #3.65 clk_b = ~clk_b;

    localparam int N = 1000;
    int  bad  = 0;
    bit  on   = 1'b0;
    bit  prev = 1'b0;
    always @(posedge clk_b) begin
        #0.5;
        if (on && both_b && !prev) begin
            bad++;
            if (bad == 1) begin
                $display("  %0.1f ns：both_b 变成了 1", $realtime);
                #30 $dumpoff;
            end
        end
        prev = both_b;
    end

    initial begin
        cdc_sim::init();
        $dumpfile("build/both_cross.vcd");
        $dumpvars(0, tb_both_cross);
        repeat (6) @(posedge clk_b);
        on = 1'b1;
        for (int i = 0; i < N; i++) begin
            repeat (3) @(negedge clk_a);
            x = ~x;
            y = ~y;
        end
        #50;
        $display("x、y 交接 %0d 次，clk_b 域误以为“两个都成立” %0d 次", N, bad);
        if (bad != 0) begin
            $display("FAIL  both_cross：收到了发送端从来没有过的情形");
            $fatal(1, "毛刺被采到了");
        end
        $display("PASS  both_cross");
        $finish;
    end
endmodule
