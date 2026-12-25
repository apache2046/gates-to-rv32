// rise3 的测试台：先给一个干净的上升沿，再给一个落在两个时钟沿之间的毛刺，然后随机
`timescale 1ns/1ps
module tb_rise3;
    logic clk = 1'b0;
    logic rst, d, p_moore, p_mealy, p_reg;
    logic was = 1'b0;                   // 参考模型：上一个时钟沿采到的 d
    int   n_moore = 0, n_mealy = 0, n_reg = 0, bad = 0;

    rise3 dut (.clk, .rst, .d, .p_moore, .p_mealy, .p_reg);

    always #5 clk = ~clk;

    // 各数一数“从 0 变 1”的次数：直接拿这根线去触发别的东西，会触发几次
    always @(posedge p_moore) n_moore++;
    always @(posedge p_mealy) n_mealy++;
    always @(posedge p_reg)   n_reg++;

    task automatic step(input logic v);
        logic rose;
        @(negedge clk) d = v;
        #1;
        rose = v && !was;
        if (p_mealy !== rose) bad++;                            // Mealy：这个周期就要有
        @(posedge clk); #1;
        if (p_moore !== rose || p_reg !== rose) bad++;          // 另外两个：下一个周期
        was = v;
    endtask

    initial begin
        $dumpfile("build/rise3.vcd");
        $dumpvars(0, tb_rise3);
        rst = 1'b1; d = 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        step(0); step(1); step(1); step(1); step(0); step(0);
        @(posedge clk);
        #2 d = 1'b1;                                            // 毛刺：两个上升沿之间冒了 3 ns
        #3 d = 1'b0;
        step(0); step(0);
        $display("一个干净的上升沿，加一个 3 ns 的毛刺，各报了几声：Moore %0d，Mealy %0d，Mealy 加触发器 %0d",
                 n_moore, n_mealy, n_reg);
        repeat (2000) step(1'($urandom));
        if (bad != 0) begin
            $display("FAIL  rise3：有 %0d 处不对", bad);
            $fatal(1);
        end
        $display("PASS  rise3：2000 位随机输入，三种做法的时刻都对");
        $finish;
    end
endmodule
