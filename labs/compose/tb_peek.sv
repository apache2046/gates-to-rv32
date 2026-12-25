// 一个偷看内部的测试台：发一条命令，再直接去看 2 号灯的模式存进了哪根线
`timescale 1ns/1ps
module tb_peek;
    logic       clk = 1'b0, rst = 1'b1, rx = 1'b1, tx;
    logic [3:0] lamp;

    panel #(.CLK_HZ(1_000_000), .BAUD(125_000), .TICK_HZ(20_000)) dut (.clk, .rst, .rx, .tx, .lamp);

    always #5 clk = ~clk;

    task automatic put(input logic [7:0] v);
        logic [9:0] frame;
        frame = {1'b1, v, 1'b0};
        for (int i = 0; i < 10; i++) begin
            rx = frame[i];
            repeat (8) @(negedge clk);
        end
    endtask

    initial begin
        repeat (3) @(negedge clk);
        rst = 1'b0;
        repeat (100) @(negedge clk);                    // 接收器先要看到线上安静一阵
        put(8'h42);                                     // WRITE MODE，2 号灯
        put(8'h01);                                     // ON
        repeat (20) @(negedge clk);
        if (dut.m2 !== 2'd1) $fatal(1, "FAIL  peek：dut.m2 = %0d，应当是 1", dut.m2);
        $display("PASS  peek：2 号灯的模式存进了 dut.m2");
        $finish;
    end
endmodule
