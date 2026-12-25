// 看门狗在随机的时刻复位 a 域 500 次，看 b 域抄到的状态是不是一直恰好有一位是 1。
`timescale 1ns/1ps
module tb_rdc_top;
    logic       clk = 1'b0, rst = 1'b1, start = 1'b0, wdog = 1'b0;
    logic [1:0] st_a, st_b;

    rdc_top dut (.clk, .rst, .start, .wdog, .st_a, .st_b);

    always #5 clk = ~clk;

    localparam int N = 500;
    int bad = 0;
    always @(posedge clk) begin
        #1;
        if (!rst && $countones(st_b) != 1) begin
            bad++;
            if (bad <= 3) $display("  %0.0f ns：b 域抄到了 %b", $realtime, st_b);
            if (bad == 1) begin
                #40 $dumpoff;
            end
        end
    end

    initial begin
        cdc_sim::init();
        $dumpfile("build/rdc_top.vcd");
        $dumpvars(0, tb_rdc_top);
        repeat (4) @(negedge clk);
        rst = 1'b0;
        repeat (4) @(negedge clk);
        for (int i = 0; i < N; i++) begin
            start = 1'b1;
            @(negedge clk) start = 1'b0;
            repeat (3) @(negedge clk);
            #(cdc_sim::rnd_ns(10.0)) wdog = 1'b1;               // 什么时候喊复位，不挑
            #35 wdog = 1'b0;
            repeat (6) @(negedge clk);
        end
        $display("a 域被单独复位 %0d 次，b 域抄到不存在的状态 %0d 次", N, bad);
        if (bad != 0) begin
            $display("FAIL  rdc_top：复位打在 b 域采样的那一刻");
            $fatal(1, "复位域没有隔开");
        end
        $display("PASS  rdc_top");
        $finish;
    end
endmodule
