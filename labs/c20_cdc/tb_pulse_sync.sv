// 从 clk_a 域发 100 个一拍宽的脉冲，数 clk_b 域收到几个。旋钮：
//   make sim-pulse_sync PLUS="+ta=10 +tb=33 +gap=12"     两个时钟的周期（ns）、相邻两个脉冲隔几拍（clk_a 的拍）
//   make sim-pulse_sync DUT=bugs/pulse_naive.sv           换成“直接同步脉冲”的错误做法
//   make sim-pulse_sync META=1 PLUS="+seed=3"             打开亚稳态模型，换一个随机种子
`timescale 1ns/1ps
module tb_pulse_sync;
    real ta = 10.0, tb = 33.0;      // clk_a、clk_b 的周期
    int  gap = 12;                  // 相邻两个脉冲的起点隔几拍
    int  n   = 100;

    logic clk_a = 1'b0, clk_b = 1'b0, rst_a = 1'b1, rst_b = 1'b1, pulse_a = 1'b0, pulse_b;

    pulse_sync dut (.*);

    always #(ta / 2) clk_a = ~clk_a;
    always #(tb / 2) clk_b = ~clk_b;

    int sent = 0, got = 0;
    always @(posedge clk_a) if (pulse_a) sent++;
    always @(posedge clk_b) if (pulse_b === 1'b1) got++;

    int  seed   = 1;
    real window = 1.0;              // 亚稳态模型的随机种子和窗口（ns），META=1 时才用得到
    bit  ok;
    initial begin
        void'($value$plusargs("ta=%f", ta));
        void'($value$plusargs("tb=%f", tb));
        void'($value$plusargs("gap=%d", gap));
        void'($value$plusargs("seed=%d", seed));
        void'($value$plusargs("window=%f", window));
        ok = cdc_sim::setup(seed, window);
        if ($test$plusargs("wave")) begin
            $dumpfile("build/pulse_sync.vcd");
            $dumpvars(0, tb_pulse_sync);
        end
        #1;
        repeat (4) @(posedge clk_a);
        repeat (4) @(posedge clk_b);
        @(negedge clk_a) rst_a = 1'b0;
        @(negedge clk_b) rst_b = 1'b0;
        repeat (4) @(posedge clk_b);
        for (int i = 0; i < n * gap; i++) begin
            @(negedge clk_a) pulse_a = (i % gap == 0);      // 每 gap 拍里有一拍是 1
        end
        @(negedge clk_a) pulse_a = 1'b0;
        repeat (8) @(posedge clk_b);
        repeat (8) @(posedge clk_a);
        $display("clk_a %0.1f ns，clk_b %0.1f ns，脉冲间隔 %0d 拍：发了 %0d 个，收到 %0d 个", ta, tb, gap, sent, got);
        if (got != sent) $fatal(1, "tb_pulse_sync：个数对不上");
        $display("PASS  tb_pulse_sync");
        $finish;
    end
endmodule
