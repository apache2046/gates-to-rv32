// 随机激励 + 参考模型 + 记分板。旋钮都可以在命令行上改：
//   make test-random PLUS="+seed=7 +n=20000 +push=80 +pop=40"
//   make test-random PLUS="+mix"            两个概率每 50 拍重抽一次
`timescale 1ns/1ps
module tb_random;
    localparam int WIDTH = 8;
    localparam int DEPTH = 16;

    logic             clk = 1'b0;
    logic             rst, in_valid, in_ready, out_valid, out_ready;
    logic [WIDTH-1:0] in_data, out_data;

    fifo #(.WIDTH(WIDTH), .DEPTH(DEPTH)) dut (.*);

`ifdef CHECKER
    fifo_chk #(.WIDTH(WIDTH), .DEPTH(DEPTH)) chk (.*, .count());      // 第三式：断言检查器
`endif

    always #5 clk = ~clk;

    // ── 随机数：自己写的 xorshift。同一个种子，在任何仿真器上都是同一串数 ──
    int unsigned rng;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    // ── 旋钮 ──
    int seed   = 1;       // 随机种子：同一个种子，每次跑出完全相同的激励
    int n      = 2000;    // 跑多少拍
    int p_push = 50;      // 每一拍上游有数据的概率（百分比）
    int p_pop  = 75;      // 每一拍下游肯接收的概率（百分比）
    bit mix    = 1'b0;    // +mix：让上面两个概率自己也随机变化

    // ── 参考模型：一个 SystemVerilog 队列，天生就是先进先出 ──
    logic [WIDTH-1:0] model [$];
    logic [WIDTH-1:0] want;
    int               errors = 0;

    // ── 覆盖统计：激励有没有把电路逼到那些要紧的情形 ──
    int pushes = 0, pops = 0, c_empty = 0, c_full = 0, c_both = 0, c_stall = 0;
    int level [DEPTH + 2];                    // 队列里有 k 个数据的拍数

    // ── 记分板：每个上升沿看握手结果，更新模型并比对 ──
    always @(posedge clk) if (!rst) begin
        level[model.size() > DEPTH ? DEPTH + 1 : model.size()]++;
        if (model.size() == 0)        c_empty++;
        if (model.size() >= DEPTH)    c_full++;
        if (in_valid && !in_ready)    c_stall++;
        if (in_valid && in_ready && out_valid && out_ready) c_both++;

        if (out_valid && out_ready) begin               // 读出了一个：它应当是模型里最老的那个
            pops++;
            if (model.size() == 0) begin
                if (errors < 4) $display("FAIL  %0t：读出 %h，但按模型队列是空的", $time, out_data);
                errors++;
            end else begin
                want = model.pop_front();
                if (out_data !== want) begin
                    if (errors < 4) $display("FAIL  %0t：读出 %h，应为 %h（第 %0d 次读出）", $time, out_data, want, pops);
                    errors++;
                end
            end
        end
        if (in_valid && in_ready) begin                 // 写入了一个：记进模型
            pushes++;
            model.push_back(in_data);
        end
    end

    initial begin
        void'($value$plusargs("seed=%d", seed));
        void'($value$plusargs("n=%d", n));
        void'($value$plusargs("push=%d", p_push));
        void'($value$plusargs("pop=%d", p_pop));
        mix = $test$plusargs("mix");
        rng =32'h9E37_79B9 * (seed + 1);               // 用种子初始化随机数发生器（不能是 0）
        if ($test$plusargs("wave")) begin
            $dumpfile("build/random.vcd");
            $dumpvars(0, tb_random);
        end
        for (int i = 0; i < DEPTH + 2; i++) level[i] = 0;
        rst = 1'b1; in_valid = 1'b0; in_data = '0; out_ready = 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < n; i++) begin
            @(negedge clk);
            if (mix && i % 50 == 0) begin               // +mix：每 50 拍把两个概率重抽一次
                p_push = 10 + 40 * int'(rnd() % 3);     // 10%、50% 或 90%
                p_pop  = 10 + 40 * int'(rnd() % 3);
            end
            in_valid  = (rnd() % 100 < p_push);
            in_data   = WIDTH'(rnd());
            out_ready = (rnd() % 100 < p_pop);
            if (errors != 0) break;                     // 出了错就停在案发现场附近
        end
        @(negedge clk);
        if (mix) $display("种子 %0d，%0d 拍，写入、读出概率每 50 拍重抽一次", seed, n);
        else     $display("种子 %0d，%0d 拍，写入概率 %0d%%，读出概率 %0d%%", seed, n, p_push, p_pop);
        $display("覆盖  写入 %0d 次  读出 %0d 次  同拍读写 %0d 次  空 %0d 拍  满 %0d 拍  满时还想写 %0d 拍",
                 pushes, pops, c_both, c_empty, c_full, c_stall);
        if ($test$plusargs("hist"))
            for (int i = 0; i <= DEPTH; i++) $display("L %0d %0d", i, level[i]);
        if (errors != 0) $fatal(1, "tb_random：记分板发现 %0d 处不对", errors);
        $display("PASS  tb_random");
        $finish;
    end
endmodule
