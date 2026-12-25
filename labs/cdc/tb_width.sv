// 一个脉冲要多宽，对面的两级同步器才一定看得见？把宽度从 2 ns 扫到 20 ns，每种宽度在随机的时刻发 1000 次。
// clk 的周期是 10 ns。
//   make width            普通仿真          make width META=1     打开亚稳态模型
`timescale 1ns/1ps
module tb_width;
    logic clk = 1'b0, d = 1'b0, q;

    sync2 dut (.clk, .d, .q);

    always #5 clk = ~clk;

    localparam int N = 1000;
    int  cyc, seen, least, most;
    bit  count = 1'b0;
    always @(posedge clk) begin
        #1;
        if (count && q) cyc++;                      // 这个脉冲在对面占了几个周期
    end

    initial begin
        cdc_sim::init();
        $display("脉冲宽 ns  收到的比例  在对面占几个周期");
        for (int w = 2; w <= 20; w++) begin
            seen  = 0;
            least = 99;
            most  = 0;
            for (int i = 0; i < N; i++) begin
                #(40.0 + cdc_sim::rnd_ns(10.0));
                cyc   = 0;
                count = 1'b1;
                d     = 1'b1;
                #(1.0 * w) d = 1'b0;
                #45 count = 1'b0;
                if (cyc > 0)     seen++;
                if (cyc < least) least = cyc;
                if (cyc > most)  most  = cyc;
            end
            $display("%6d     %5.1f %%     %0d – %0d", w, 100.0 * seen / N, least, most);
        end
        $display("PASS  width");
        $finish;
    end
endmodule
