// 练习 racetb 的参考答案：输入一律在下降沿改，离采样它的上升沿半个周期
`timescale 1ns/1ps
module tb_counter;
    logic       clk = 1'b0;
    logic       rst = 1'b1, en = 1'b0;
    logic [3:0] q;
    logic [3:0] want = 4'd0;

    counter dut (.clk(clk), .rst(rst), .en(en), .q(q));

    always #5 clk = ~clk;

    // 给 en 一个周期的值，然后核对：en 为 1 就该加 1，为 0 就该不变
    task automatic step(input logic value);
        @(negedge clk);
        en = value;
        @(negedge clk);                 // 中间正好隔着一个上升沿
        en = 1'b0;
        if (value) want = want + 4'd1;
        if (q !== want) begin
            $display("FAIL  counter：%0t，en 给的是 %b，q = %0d，应当是 %0d",
                     $time, value, q, want);
            $fatal(1);
        end
    endtask

    initial begin
        $timeformat(-9, 0, " ns", 0);
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < 40; i++) step((i % 3) != 1);
        $display("PASS  counter");
        $finish(0);
    end
endmodule
