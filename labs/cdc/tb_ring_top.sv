// 复位 500 次，每次在随机的时刻松开，跑 12 个周期，看环里是不是一直恰好有一个 1。
`timescale 1ns/1ps
module tb_ring_top;
    logic       clk = 1'b0, arst_n = 1'b0;
    logic [3:0] st;

    ring_top dut (.clk, .arst_n, .st);

    always #5 clk = ~clk;

    localparam int N = 500;
    int bad = 0;

    initial begin
        cdc_sim::init();
        $dumpfile("build/ring_top.vcd");
        $dumpvars(0, tb_ring_top);
        for (int i = 0; i < N; i++) begin
            #(30.0 + cdc_sim::rnd_ns(10.0));
            arst_n = 1'b1;
            repeat (12) @(posedge clk);
            #1;
            if ($countones(st) != 1) begin
                bad++;
                if (bad <= 3) $display("  第 %0d 次复位之后，环里是 %b", i + 1, st);
                if (bad == 1) $dumpoff;
            end
            #(cdc_sim::rnd_ns(10.0)) arst_n = 1'b0;             // 拉低的时刻也不挑
        end
        $display("复位 %0d 次，环坏掉 %0d 次", N, bad);
        if (bad != 0) begin
            $display("FAIL  ring_top：几只触发器没有在同一个周期里出复位");
            $fatal(1, "复位松开得太随便");
        end
        $display("PASS  ring_top");
        $finish;
    end
endmodule
