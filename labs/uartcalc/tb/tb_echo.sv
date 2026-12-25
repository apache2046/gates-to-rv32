// 里程碑 1 的验收：2000 个随机字节一个紧挨一个地送进去，要原样、按次序送回来
`timescale 1ns/1ps
module tb_echo;
    localparam int CPB = 8;                             // 一位 8 个周期：仿真快一些
    localparam int N   = 2000;

    logic       clk = 1'b0, rst = 1'b1, rx = 1'b1, tx;
    logic [7:0] want [$];
    int         got = 0;

    echo #(.CLKS_PER_BIT(CPB)) dut (.clk, .rst, .rx, .tx);

    always #5 clk = ~clk;

    task automatic send(input logic [7:0] c);
        logic [9:0] frame;
        frame = {1'b1, c, 1'b0};
        for (int i = 0; i < 10; i++) begin
            rx = frame[i];
            repeat (CPB) @(negedge clk);
        end
    endtask

    initial forever begin : listen
        logic [7:0] c, w;
        @(negedge tx);
        repeat (CPB + CPB / 2) @(negedge clk);
        for (int i = 0; i < 8; i++) begin
            c[i] = tx;
            repeat (CPB) @(negedge clk);
        end
        if (tx !== 1'b1) $fatal(1, "FAIL  m1：第 %0d 个字节的停止位不是 1", got + 1);
        if (want.size() == 0) $fatal(1, "FAIL  m1：多送回来一个 %h", c);
        w = want.pop_front();
        got++;
        if (c !== w) $fatal(1, "FAIL  m1：第 %0d 个字节应当是 %h，送回来的是 %h", got, w, c);
    end

    initial begin
        logic [7:0] c;
        $dumpfile("build/echo.vcd");
        $dumpvars(0, tb_echo);
        repeat (3) @(negedge clk);
        rst = 1'b0;
        repeat (4 * CPB) @(negedge clk);
        for (int i = 0; i < N; i++) begin
            c = (i < 3) ? 8'("a" + 8'(i)) : 8'($urandom);
            want.push_back(c);
            send(c);
            if (i == 8) $dumpoff;
        end
        repeat (40 * CPB) @(negedge clk);
        if (got != N) $fatal(1, "FAIL  m1：送进去 %0d 个字节，只送回来 %0d 个", N, got);
        $display("PASS  m1：%0d 个字节一个不少，次序不乱，中间没有停过", N);
        $finish;
    end
endmodule
