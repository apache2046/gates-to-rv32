// ticker 的测试台：170 个周期里 tick 应当恰好出现 17 次，每次隔 10 个周期；
// count 每来一个 tick 加 1，数过 15 回到 0（分频时钟的版本允许晚一两个周期，所以隔几拍再看）
`timescale 1ns/1ps
module tb_ticker;
    logic       clk = 1'b0, rst = 1'b0, tick, last;
    logic [3:0] count;

    ticker #(.DIV(10)) dut (.clk(clk), .rst(rst), .tick(tick), .count(count), .last(last));

    always #5 clk = ~clk;

    int cycles = 0, ticks = 0, last_tick = -1;
    always @(negedge clk) if (!rst) begin
        cycles++;
        if (tick) begin
            if (last_tick >= 0 && cycles - last_tick != 10) begin
                $display("FAIL  ticker：两个 tick 隔了 %0d 个周期，应当是 10", cycles - last_tick);
                $fatal(1, "tick 的间隔不对");
            end
            last_tick = cycles;
            ticks++;
        end
    end

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/ticker.vcd");
        $dumpvars(0, tb_ticker);
        #1 rst = 1'b1;
        repeat (2) @(posedge clk);
        @(negedge clk); rst = 1'b0;
        repeat (175) @(posedge clk);
        #1;
        $display("%0d 个周期里 tick 出现 %0d 次，count 停在 %0d（17 除以 16 的余数是 1）", cycles, ticks, count);
        if (ticks != 17 || count !== 4'd1) begin
            $display("FAIL  ticker：应当是 17 次，count 应当是 1");
            $fatal(1, "数得不对");
        end
        $display("PASS  ticker");
        $finish;
    end
endmodule
