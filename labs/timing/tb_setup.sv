// 同一个计数器，触发器和加 1 都带上延迟，把时钟周期一点一点缩短，看从哪里开始数错。
// 触发器 0.5 ns + 加 1 最慢 6 ns + 建立时间 0.5 ns = 7 ns，所以 7 ns 应当刚好，短一点就不行。
// 加 +T=6000 只跑一个周期长度，并录下波形
`timescale 1ps/1ps
module tb_setup;
    int         T = 10000;                    // 时钟周期，单位 ps
    logic       clk = 1'b0, rst = 1'b1;
    logic [7:0] q, inc, d;

    real_ff  #(.W(8), .TCQ(500), .TSU(500), .THD(200)) u_ff  (.clk(clk), .d(d), .q(q));
    real_inc #(.W(8), .TMIN(1000), .TMAX(6000))        u_inc (.a(q), .y(inc));
    assign d = rst ? 8'd0 : inc;

    always #(T / 2) clk = ~clk;

    int n_bad = 0;
    task automatic try(input int period, input logic want_ok);
        logic  ok;
        string word;
        T = period;
        @(posedge clk); #500 rst = 1'b1;      // rst 也像从触发器里出来的一样，沿之后 0.5 ns 才变
        repeat (4) @(posedge clk);
        #500 rst = 1'b0;
        repeat (20) @(posedge clk);
        #600;                                 // 等第 20 个沿的新值出来
        ok = (q === 8'd20);
        if (ok) word = "对"; else word = "错";
        $display("  周期 %4.1f ns（%5.1f MHz）：数 20 个周期，q = %0d  %s", period / 1000.0, 1.0e6 / period, q, word);
        if (ok != want_ok) n_bad++;
    endtask

    int one;
    initial begin
        if ($value$plusargs("T=%d", one)) begin
            $dumpfile("build/setup.vcd");
            $dumpvars(0, tb_setup);
            try(one, one >= 7000);
        end else begin
            try(10000, 1'b1);
            try(8000,  1'b1);
            try(7200,  1'b1);
            try(7000,  1'b1);
            try(6900,  1'b0);
            try(6000,  1'b0);
        end
        if (n_bad != 0) begin
            $display("FAIL  setup：%0d 个周期长度的结果和 0.5 + 6 + 0.5 = 7 ns 对不上", n_bad);
            $fatal(1);
        end
        $display("PASS  setup：结果都和 0.5 + 6 + 0.5 = 7 ns 这笔账一致");
        $finish;
    end
endmodule
