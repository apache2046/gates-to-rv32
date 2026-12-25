// 量水位：上游连续来 burst 个，一个周期一个；下游每 p 个周期里收 r 个。FIFO 里最多积多少？
//   make level B=64 R=3 P=4
// 突发从下游节奏的哪个位置开始，结果会差一两个，所以 p 种起点都试一遍，报最坏的。加 +trace 会把最坏那次的水位逐周期打印出来
`timescale 1ns/1ps
module tb_level;
    logic       clk = 1'b0;
    logic       rst, in_valid, in_ready, out_valid, out_ready;
    logic [7:0] in_data, out_data;
    logic [9:0] count;
    int         burst, r, p, most, least, worst, at;

    fifo_cnt #(.WIDTH(8), .DEPTH(1000)) q (.*);

    always #5 clk = ~clk;

    // 跑一次突发，返回最高水位
    task automatic run(input int phase, input logic trace, output int top);
        int sent, cyc;
        sent = 0; cyc = 0; top = 0;
        rst = 1'b1; in_valid = 1'b0; out_ready = 1'b0; in_data = '0;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        while (sent < burst || count != 0) begin
            in_valid  = (sent < burst);
            out_ready = ((cyc + phase) % p) < r;
            @(posedge clk);
            if (in_valid && in_ready) sent++;
            #1;
            cyc++;
            if (int'(count) > top) top = int'(count);
            if (trace) $display("水位 %0d %0d", cyc, count);
            @(negedge clk);
        end
    endtask

    initial begin
        if (!$value$plusargs("burst=%d", burst)) burst = 64;
        if (!$value$plusargs("r=%d", r))         r = 3;
        if (!$value$plusargs("p=%d", p))         p = 4;
        worst = 0; least = 1000; at = 0;
        for (int k = 0; k < p; k++) begin
            run(k, 1'b0, most);
            if (most > worst) begin worst = most; at = k; end
            if (most < least) least = most;
        end
        if ($test$plusargs("trace")) run(at, 1'b1, most);
        $display("突发 %0d 个，每 %0d 个周期收 %0d 个：%0d 种起点，最高水位 %0d – %0d，深度要 %0d", burst, p, r, p, least, worst, worst);
        $finish;
    end
endmodule
