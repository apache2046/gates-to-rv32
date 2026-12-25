// 什么时候改输入？同一个计数器，en 高 4 次、每次一个周期，按理应当数到 4。
// 缺省在上升沿那一刻改 en（不该这样写）；运行时加 +neg 就改在下降沿
`timescale 1ns/1ps
module tb_race;
    logic       clk = 1'b0;
    logic       rst, en;
    logic [3:0] q;

    counter #(.W(4)) dut (.clk(clk), .rst(rst), .en(en), .q(q));

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/race.vcd");
        $dumpvars(0, tb_race);
        rst = 1'b1; en = 1'b0;
        @(negedge clk); rst = 1'b0;
        if ($test$plusargs("neg")) begin
            repeat (4) begin
                @(negedge clk); en = 1'b1;
                @(negedge clk); en = 1'b0;
            end
        end else begin
            repeat (4) begin
                @(posedge clk); en = 1'b1;      // 电路也在这一刻采样：它看到的是改之前还是改之后？
                @(posedge clk); en = 1'b0;
            end
        end
        repeat (2) @(negedge clk);
        $display("  en 高了 4 次，每次一个周期，计数器数到 %0d", q);
        $finish(0);
    end
endmodule
