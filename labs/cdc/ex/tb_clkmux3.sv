// clkmux3 的测试台：三个时钟（10 ns、7.3 ns、33 ns）之间随机切换 600 次。
// 查两件事：clk_out 上没有比最快的时钟半个周期还窄的脉冲；每次切换完，clk_out 的快慢就是选中的那个时钟
`timescale 1ns/1ps
module tb_clkmux3;
    logic [2:0] clk_in = 3'b000, want = 3'b001;
    logic       rst_n = 1'b0, clk_out;

    clkmux3 dut (.clk_in, .rst_n, .want, .clk_out);

    always #5.0  clk_in[0] = ~clk_in[0];
    always #3.65 clk_in[1] = ~clk_in[1];
    always #16.5 clk_in[2] = ~clk_in[2];

    real T [3] = '{10.0, 7.3, 33.0};
    bit  on = 1'b0;
    int  edges = 0, wrong = 0;
    real t_last = 0, w, narrow = 1e9;
    always @(clk_out) begin
        w = $realtime - t_last;
        if (on && w < narrow) narrow = w;
        if (clk_out) edges++;
        t_last = $realtime;
    end

    int  k = 0, n;
    real got;
    initial begin
        cdc_sim::init();
        #3 rst_n = 1'b1;
        #300 on = 1'b1;
        for (int i = 0; i < 600; i++) begin
            #(cdc_sim::rnd_ns(40.0));
            k    = (k + 1 + cdc_sim::rnd() % 2) % 3;
            want = 3'b001 << k;
            #250;                                   // 足够切换完成
            edges = 0;
            #660;
            n   = edges;
            got = 660.0 / n;
            if (n == 0 || got > T[k] * 1.1 || got < T[k] * 0.9) begin
                wrong++;
                if (wrong <= 3) $display("  选了 clk_in[%0d]（周期 %0.1f ns），660 ns 里 clk_out 来了 %0d 个上升沿", k, T[k], n);
            end
        end
        $display("切换 600 次，clk_out 上最窄的脉冲 %0.2f ns；最快的时钟半个周期是 3.65 ns", narrow);
        if (narrow < 3.64 || wrong != 0) begin
            if (narrow < 3.64) $display("FAIL  clkmux3：有毛刺");
            else               $display("FAIL  clkmux3：有 %0d 次切换之后，出来的不是选中的时钟", wrong);
            $fatal(1, "时钟切换不对");
        end
        $display("PASS  clkmux3");
        $finish;
    end
endmodule
