// tick 每 10 拍出现一次，count 跟着它数。
`timescale 1ns/1ps
module tb_ticker;
    logic       clk = 1'b0, rst = 1'b0, tick, last;
    logic [3:0] count;

    ticker #(.DIV(10)) dut (.*);

    always #5 clk = ~clk;

    int ticks = 0, cycles = 0;
    always @(posedge clk) if (!rst) begin
        cycles++;
        if (tick) ticks++;
    end

    initial begin
        if ($test$plusargs("wave")) begin
            $dumpfile("build/ticker.vcd");
            $dumpvars(0, tb_ticker);
        end
        #1 rst = 1'b1;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        repeat (100) @(posedge clk);
        #1;
        $display("%0d 拍里 tick 出现 %0d 次，count 数到 %0d", cycles, ticks, count);
        if (ticks != 10 || (count !== 4'd10 && count !== 4'd9)) $fatal(1, "tb_ticker：数得不对");
        $display("PASS  ticker");
        $finish;
    end
endmodule
