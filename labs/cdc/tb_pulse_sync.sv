// 从 clk_a 域发 100 个一个周期宽的脉冲，数 clk_b 域收到几个。
//   PLUS="+ta=10 +tb=33 +gap=12"      两个时钟的周期（ns）；相邻两个脉冲的起点隔几个 clk_a 周期
//   DUT=bugs/pulse_naive.sv           换成“直接同步脉冲”的做法
`timescale 1ns/1ps
module tb_pulse_sync;
    real ta = 10.0, tb = 33.0;
    int  gap = 12, n = 100;

    logic clk_a = 1'b0, clk_b = 1'b0, rst_a = 1'b1, rst_b = 1'b1, pulse_a = 1'b0, pulse_b;

    pulse_sync dut (.clk_a, .rst_a, .pulse_a, .clk_b, .rst_b, .pulse_b);

    always #(ta / 2) clk_a = ~clk_a;
    always #(tb / 2) clk_b = ~clk_b;

    int sent = 0, got = 0;
    always @(posedge clk_a) if (pulse_a) sent++;
    always @(posedge clk_b) if (pulse_b === 1'b1) got++;

    initial begin
        void'($value$plusargs("ta=%f", ta));
        void'($value$plusargs("tb=%f", tb));
        void'($value$plusargs("gap=%d", gap));
        cdc_sim::init();
        $dumpfile("build/pulse_sync.vcd");
        $dumpvars(0, tb_pulse_sync);
        #1;
        repeat (4) @(posedge clk_a);
        repeat (4) @(posedge clk_b);
        @(negedge clk_a) rst_a = 1'b0;
        @(negedge clk_b) rst_b = 1'b0;
        repeat (4) @(posedge clk_b);
        for (int i = 0; i < n * gap; i++) begin
            @(negedge clk_a) pulse_a = (i % gap == 0);      // 每 gap 个周期里有一个周期是 1
        end
        @(negedge clk_a) pulse_a = 1'b0;
        repeat (8) @(posedge clk_b);
        repeat (8) @(posedge clk_a);
        $display("clk_a %0.0f ns，clk_b %0.0f ns，每 %0d 个周期一个脉冲：发了 %0d 个，收到 %0d 个", ta, tb, gap, sent, got);
        if (got != sent) begin
            $display("FAIL  pulse_sync：个数对不上");
            $fatal(1, "丢了，或者多了");
        end
        $display("PASS  pulse_sync");
        $finish;
    end
endmodule
