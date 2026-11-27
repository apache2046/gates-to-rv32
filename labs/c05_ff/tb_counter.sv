`timescale 1ns/1ps
module tb_counter;
    logic       clk = 1'b0;
    logic       rst, en;
    logic [3:0] q;

    counter #(.W(4)) dut (.*);

    always #5 clk = ~clk;

    // 等一个上升沿，再过 1 ns 检查：此时寄存器已经更新
    task automatic tick(input logic [3:0] want);
        @(posedge clk); #1;
        if (q !== want) $fatal(1, "%0t：q=%0d，期望 %0d", $time, q, want);
    endtask

    initial begin
        $dumpfile("build/counter.vcd");
        $dumpvars(0, tb_counter);
        // 输入一律在时钟下降沿改变，离采样它的上升沿远远的
        rst = 1'b1; en = 1'b0;
        tick(4'd0);                                  // 复位
        @(negedge clk) rst = 1'b0; en = 1'b1;
        for (int i = 1; i <= 5; i++) tick(i[3:0]);   // 1、2、3、4、5
        @(negedge clk) en = 1'b0;
        tick(4'd5); tick(4'd5);                      // 使能关掉：保持
        @(negedge clk) en = 1'b1;
        for (int i = 6; i <= 15; i++) tick(i[3:0]);
        tick(4'd0);                                  // 15 之后回到 0
        tick(4'd1);
        @(negedge clk) rst = 1'b1;
        tick(4'd0);                                  // 复位优先于使能
        $display("PASS  counter");
        $finish;
    end
endmodule
