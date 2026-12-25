// 练习 racetb：这份测试台和被测的计数器抢同一个时钟沿。
// 设计 counter.sv 没有错，可是 Verilator 说 PASS，Icarus 说 FAIL。
// 只改测试台：要求两个仿真器都 PASS，而且仍然抓得住 bugs/ 里两份写错的计数器。
// 裁判还会盯着 rst 和 en：不许在上升沿的那一刻变（用 <= 改的不算，那要到 NBA 区才变）。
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
        @(posedge clk);
        en = value;
        @(posedge clk);
        en = 1'b0;
        if (value) want = want + 4'd1;
        #1;
        if (q !== want) begin
            $display("FAIL  counter：%0t，en 给的是 %b，q = %0d，应当是 %0d",
                     $time, value, q, want);
            $fatal(1);
        end
    endtask

    initial begin
        $timeformat(-9, 0, " ns", 0);
        repeat (2) @(posedge clk);
        rst = 1'b0;
        for (int i = 0; i < 40; i++) step((i % 3) != 1);
        $display("PASS  counter");
        $finish(0);
    end
endmodule
