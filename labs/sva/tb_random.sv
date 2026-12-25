// 随机激励 + 参考模型 + scoreboard（上一章的办法），外加可以打开的断言检查器。旋钮在命令行上改：
//   make sim-random PLUS="+seed=7 +n=20000 +push=80 +pop=40"
//   make sim-random PLUS="+mix"       写入、读出的概率每 50 个周期重抽一次
//   make sim-random CHK=1             挂上 fifo_chk
`timescale 1ns/1ps
module tb_random;
    localparam int WIDTH = 8;
    localparam int DEPTH = 16;

    logic             clk = 1'b0;
    logic             rst, in_valid, in_ready, out_valid, out_ready;
    logic [WIDTH-1:0] in_data, out_data;

    fifo #(.WIDTH(WIDTH), .DEPTH(DEPTH)) dut (.*);

`ifdef CHECKER
    fifo_chk #(.WIDTH(WIDTH), .DEPTH(DEPTH)) chk (.*, .count());
`endif

    always #5 clk = ~clk;

    // 随机数自己写：同一个种子，在任何仿真器上都是同一串数
    int unsigned rng;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    int seed = 1, n = 2000, p_push = 50, p_pop = 75;
    bit mix  = 1'b0, go = 1'b0;

    // scoreboard：写成功就记进队列，读成功就和队首比
    logic [WIDTH-1:0] model [$];
    logic [WIDTH-1:0] want;
    int               pops = 0, full_cycles = 0, errors = 0;

    always @(posedge clk) if (!rst) begin
        if (model.size() >= DEPTH) full_cycles++;
        if (out_valid && out_ready) begin
            pops++;
            if (model.size() == 0) begin
                if (errors == 0) $display("FAIL  %0d ns：读出 %h，可是队列应当是空的", $time, out_data);
                errors++;
            end else begin
                want = model.pop_front();
                if (out_data !== want) begin
                    if (errors == 0) $display("FAIL  %0d ns：第 %0d 次读出 %h，应当是 %h", $time, pops, out_data, want);
                    errors++;
                end
            end
        end
        if (in_valid && in_ready) model.push_back(in_data);
    end

    initial begin
        void'($value$plusargs("seed=%d", seed));
        void'($value$plusargs("n=%d", n));
        void'($value$plusargs("push=%d", p_push));
        void'($value$plusargs("pop=%d", p_pop));
        mix = $test$plusargs("mix");
        go  = $test$plusargs("go");                 // 出了错也不停：比较断言和 scoreboard 谁先发现时用
        rng = 32'h9E37_79B9 * (seed + 1);
        if ($test$plusargs("wave")) begin
            $dumpfile("build/random.vcd");
            $dumpvars(0, tb_random);
        end
        rst = 1'b1; in_valid = 1'b0; in_data = '0; out_ready = 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < n; i++) begin
            @(negedge clk);
            if (mix && i % 50 == 0) begin
                p_push = 10 + 40 * int'(rnd() % 3);
                p_pop  = 10 + 40 * int'(rnd() % 3);
            end
            in_valid  = (rnd() % 100 < p_push);
            in_data   = WIDTH'(rnd());
            out_ready = (rnd() % 100 < p_pop);
            if (errors != 0 && !go) break;          // 停在第一处错误附近
        end
        @(negedge clk);
        if (errors != 0) $fatal(1, "random：scoreboard 发现读出的数据不对");
        $display("PASS  random：读出 %0d 次都对，其中有 %0d 个周期队列是满的", pops, full_cycles);
        $finish;
    end
endmodule
