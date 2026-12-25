// 48 MHz 的时钟，半个周期是 10.41666… ns。精度（斜杠右边那个数）决定它被舍成多少
`ifndef PREC
`define PREC 1ps
`endif
`timescale 1ns/`PREC
module tb_round;
    logic clk = 1'b0;

    always #(500.0 / 48) clk = ~clk;

    initial begin
        repeat (1000) @(posedge clk);
        $display("数了 1000 个上升沿，走到 %0.1f ns，折合 %0.2f MHz", $realtime, 999.5e3 / $realtime);
        $finish(0);
    end
endmodule
