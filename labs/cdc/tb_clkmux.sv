// 在随机的时刻来回切换 1000 次，量 clk_out 上每一个脉冲（高的和低的都量），找出最窄的一个。
//   PLUS="+ta=10 +tb=7.3"       两个时钟的周期（ns）
//   PLUS="+stopa"               先让 clk_a 停在低电平，再切到 clk_b：看 clk_out 还来不来
`timescale 1ns/1ps
module tb_clkmux;
    real  ta = 10.0, tb = 7.3;
    logic clk_a = 1'b0, clk_b = 1'b0, rst_n = 1'b0, sel = 1'b0, clk_out;
    logic run_a = 1'b1;

    clkmux dut (.clk_a, .clk_b, .rst_n, .sel, .clk_out);

    always #(ta / 2) clk_a = run_a && !clk_a;
    always #(tb / 2) clk_b = ~clk_b;

    localparam int N = 1000;
    bit  on = 1'b0;
    int  edges = 0;
    real t_last = 0, w, narrow_h = 1e9, narrow_l = 1e9, limit;
    always @(clk_out) begin
        w = $realtime - t_last;
        if (on && t_last > 0) begin
            if (clk_out)  begin edges++; if (w < narrow_l) narrow_l = w; end      // 刚变高：刚才那一段是低
            else          if (w < narrow_h) narrow_h = w;                         // 刚变低：刚才那一段是高
        end
        t_last = $realtime;
    end

    initial begin
        void'($value$plusargs("ta=%f", ta));
        void'($value$plusargs("tb=%f", tb));
        cdc_sim::init();
        $dumpfile("build/clkmux.vcd");
        $dumpvars(0, tb_clkmux);
        #3 rst_n = 1'b1;
        repeat (4) @(posedge clk_a);
        on = 1'b1;
        if ($test$plusargs("stopa")) begin
            @(negedge clk_a) run_a = 1'b0;          // clk_a 停了，停在低电平
            #20 sel = 1'b1;
            edges = 0;
            #500;
            $display("clk_a 停住，切到 clk_b 之后 500 ns 里 clk_out 来了 %0d 个上升沿", edges);
            if (edges == 0) begin
                $display("FAIL  clkmux：旧时钟不走，切换永远完不成");
                $fatal(1, "clk_out 停了");
            end
            $display("PASS  clkmux");
            $finish;
        end
        for (int i = 0; i < N; i++) begin
            #(8.0 * (ta + tb) + cdc_sim::rnd_ns(ta + tb));
            sel = ~sel;
            if (i == 7) #(20.0 * (ta + tb)) $dumpoff;
        end
        #(8.0 * (ta + tb));
        limit = (ta < tb ? ta : tb) / 2;
        $display("切换 %0d 次，clk_out 上最窄的高脉冲 %0.2f ns，最窄的低脉冲 %0.2f ns；两个时钟的半周期是 %0.2f ns 和 %0.2f ns",
                 N, narrow_h, narrow_l, ta / 2, tb / 2);
        if (narrow_h < limit - 0.01 || narrow_l < limit - 0.01) begin
            $display("FAIL  clkmux：冒出了比半个周期还窄的脉冲");
            $fatal(1, "时钟上有毛刺");
        end
        $display("PASS  clkmux");
        $finish;
    end
endmodule
