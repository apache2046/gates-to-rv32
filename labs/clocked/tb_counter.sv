// counter 的测试台：输入在下降沿改，结果在上升沿之后 1 ns 看
`timescale 1ns/1ps
module tb_counter;
    logic       clk = 1'b0;
    logic       rst, en;
    logic [3:0] q;

    counter #(.W(4)) dut (.clk(clk), .rst(rst), .en(en), .q(q));

    always #5 clk = ~clk;                    // 周期 10 ns，上升沿在 5、15、25 … ns

    // 走过一个上升沿，再等 1 ns：这时寄存器已经换成新值
    task automatic step(input logic [3:0] want);
        @(posedge clk); #1;
        if (q !== want) begin
            $display("FAIL  counter：%0t ns，rst=%b en=%b，q=%0d，应当是 %0d", $time, rst, en, q, want);
            $fatal(1, "数得不对");
        end
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/counter.vcd");
        $dumpvars(0, tb_counter);
        rst = 1'b1; en = 1'b0;
        step(4'd0);                                   // 第 1 个沿：复位
        @(negedge clk); rst = 1'b0; en = 1'b1;
        for (int i = 1; i <= 5; i++) step(i[3:0]);    // 1、2、3、4、5
        @(negedge clk); en = 1'b0;
        step(4'd5); step(4'd5);                       // 使能关掉：停在 5
        @(negedge clk); en = 1'b1;
        for (int i = 6; i <= 15; i++) step(i[3:0]);
        step(4'd0);                                   // 4 位数到头：15 之后是 0
        step(4'd1);
        @(negedge clk); rst = 1'b1;                   // en 还是 1：复位应当优先
        step(4'd0);
        $display("PASS  counter：复位、计数、保持、绕回、复位优先，都对");
        $finish;
    end
endmodule
