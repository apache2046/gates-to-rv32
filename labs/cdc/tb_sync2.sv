// 让 d 在和时钟毫无关系的时刻变 2000 次，数一数 q 要到第几个上升沿之后才跟上。
//   make sim-sync2            普通仿真            make sim-sync2 META=1     打开亚稳态模型
`timescale 1ns/1ps
module tb_sync2;
    logic clk = 1'b0, d = 1'b0, q;

    sync2 dut (.clk, .d, .q);

    always #5 clk = ~clk;

    localparam int N = 2000;
    int  at2 = 0, at3 = 0, edges;
    real t0, dt, shortest = 1e9, longest = 0.0;

    initial begin
        cdc_sim::init();
        $dumpfile("build/sync2.vcd");
        $dumpvars(0, tb_sync2);
        #240 $dumpoff;
    end

    initial begin
        #33;
        for (int i = 0; i < N; i++) begin
            if (i == 0)      #18.0;                                 // 头几次的时刻是定好的，方便看波形：51 ns，离下一个沿还有 4 ns
            else if (i <= 3) #(54.6 + 40.0 * i - $realtime);        // 94.6、134.6、174.6 ns，离下一个沿只有 0.4 ns
            else             #(25.0 + cdc_sim::rnd_ns(10.0));
            d     = ~d;
            t0    = $realtime;
            edges = 0;
            do begin
                @(posedge clk);
                edges++;
                dt = $realtime - t0;
                #0.01;
            end while (q !== d && edges < 5);
            if (edges == 2)      at2++;
            else if (edges == 3) at3++;
            else begin
                $display("FAIL  sync2：第 %0d 次变化，到第 %0d 个沿 q 还不对", i + 1, edges);
                $fatal(1, "q 没有跟上 d");
            end
            if (dt < shortest) shortest = dt;
            if (dt > longest)  longest  = dt;
        end
        $display("d 变了 %0d 次：第 2 个沿之后 q 跟上 %0d 次，第 3 个沿之后 %0d 次", N, at2, at3);
        $display("从 d 变到 q 变，最短 %0.1f ns，最长 %0.1f ns", shortest, longest);
        $display("PASS  sync2");
        $finish;
    end
endmodule
