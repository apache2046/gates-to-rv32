// 随机测试台：随机激励 + 参考模型 + scoreboard + 功能覆盖。旋钮都在命令行上改，不用重新编译：
//   make random PLUS="+seed=7 +n=5000 +push=80 +pop=40"
//   make random PLUS="+mix"             写入、读出的概率每 50 个周期重抽一次
//   make random PLUS="+mix +flags"      scoreboard 连 in_ready、out_valid 一起核对
//   make random PLUS="+mix +reset"      途中随机复位几次
//   make random PLUS="+mix +cov"        最后打印功能覆盖表
//   make random PLUS="+mix +wave"       记波形
//   make random PLUS=+plan=ex/cover.txt 照文件里的计划走，一行一个阶段：周期数 写% 读%；周期数是 0 表示复位一个周期
`timescale 1ns/1ps
module tb_random;
    parameter  int DEPTH = 16;
    localparam int WIDTH = 8;

    logic             clk = 1'b0;
    logic             rst, in_valid, in_ready, out_valid, out_ready;
    logic [WIDTH-1:0] in_data, out_data;

    fifo     #(.WIDTH(WIDTH), .DEPTH(DEPTH)) dut (.*);
    fifo_cov #(.DEPTH(DEPTH))                cov (.*);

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
    int seed   = 1;              // 种子：同一个种子，每次跑出完全相同的激励
    int n      = 2000;           // 跑多少个周期
    int p_push = 50;             // 每个周期上游有数据的概率，百分之几
    int p_pop  = 75;             // 每个周期下游肯收的概率，百分之几
    bit mix, flags, midrst;

    // ── 参考模型：一个队列，天生就是先进先出 ──
    logic [WIDTH-1:0] model [$];
    logic [WIDTH-1:0] want;
    int               pushes = 0, pops = 0;
    bit               failed = 1'b0;

    task automatic fail(input string why);
        if (!failed) $display("FAIL  random：%0d ns，%s", $time, why);
        failed = 1'b1;
    endtask

    // +flags：不但数据要对，满没满、空没空也要对
    task automatic check_flags();
        if (in_ready !== (model.size() < DEPTH))
            fail($sformatf("in_ready 是 %b，可是队列里有 %0d 个", in_ready, model.size()));
        if (out_valid !== (model.size() > 0))
            fail($sformatf("out_valid 是 %b，可是队列里有 %0d 个", out_valid, model.size()));
    endtask

    // ── scoreboard：每个上升沿看握手的结果，更新模型，再比对 ──
    always @(posedge clk) begin
        if (rst) begin
            model.delete();
        end else begin
            if (flags) check_flags();
            if (out_valid && out_ready) begin               // 读出了一个：它应当是模型里最老的那个
                pops++;
                if (model.size() == 0) begin
                    fail($sformatf("第 %0d 次读出 %h，可是队列应当是空的", pops, out_data));
                end else begin
                    want = model.pop_front();
                    if (out_data !== want)
                        fail($sformatf("第 %0d 次读出 %h，应当是 %h", pops, out_data, want));
                end
            end
            if (in_valid && in_ready) begin                 // 写进去了一个：记进模型
                pushes++;
                model.push_back(in_data);
            end
        end
    end

    // ── 激励：每个周期掷几次骰子。+log 把它记进文件，+replay 照着文件再来一遍 ──
    int    log = 0, tape = 0, plan = 0, left = 0, got, cycles;
    bit    done = 1'b0, clear = 1'b0;
    string path;

    task automatic drive(input int i);
        if (mix && i % 50 == 0) begin                       // +mix：每 50 个周期把两个概率重抽一次
            p_push = 10 + 40 * int'(rnd() % 3);             // 10、50 或 90
            p_pop  = 10 + 40 * int'(rnd() % 3);
        end
        in_valid  = (rnd() % 100 < p_push);
        in_data   = WIDTH'(rnd());
        out_ready = (rnd() % 100 < p_pop);
        rst       = midrst && (rnd() % 300 == 0);
    endtask

    // +plan：一个阶段走完了就读下一行，换两个概率；周期数写 0 表示复位一个周期
    task automatic next_phase();
        clear = 1'b0;
        if (left == 0) begin
            got = $fscanf(plan, "%d %d %d", left, p_push, p_pop);
            if (got != 3)       done  = 1'b1;
            else if (left == 0) clear = 1'b1;
        end
        if (left > 0) left--;
    endtask

    initial begin
        void'($value$plusargs("seed=%d", seed));
        void'($value$plusargs("n=%d", n));
        void'($value$plusargs("push=%d", p_push));
        void'($value$plusargs("pop=%d", p_pop));
        mix    = $test$plusargs("mix")   != 0;
        flags  = $test$plusargs("flags") != 0;
        midrst = $test$plusargs("reset") != 0;
        if ($value$plusargs("log=%s", path))    log  = $fopen(path, "w");
        if ($value$plusargs("replay=%s", path)) tape = $fopen(path, "r");
        if ($value$plusargs("plan=%s", path))   plan = $fopen(path, "r");
        if ($test$plusargs("wave") != 0) begin
            $dumpfile("build/random.vcd");
            $dumpvars(0, tb_random);
        end
        rng = 32'h9E37_79B9 * (seed + 1);                   // 用种子给发生器定起点，不能是 0
        rst = 1'b1; in_valid = 1'b0; in_data = '0; out_ready = 1'b0;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (cycles = 0; cycles < n && !failed; cycles++) begin
            @(negedge clk);
            if (tape == 0) begin
                if (plan != 0) next_phase();
                if (done) break;
                drive(cycles);
                if (clear) rst = 1'b1;
            end else begin
                got = $fscanf(tape, "%b %b %h %b", rst, in_valid, in_data, out_ready);
                if (got != 4) break;                        // 文件读完了
            end
            if (log != 0) $fdisplay(log, "%b %b %h %b", rst, in_valid, in_data, out_ready);
        end
        @(negedge clk);
        if (log != 0) $fclose(log);
        if ($test$plusargs("cov") != 0)  cov.report();
        if ($test$plusargs("hist") != 0) cov.histogram();
        if (failed) $fatal(1);
        $display("PASS  random：种子 %0d，%0d 个周期，写入 %0d 个，读出 %0d 个；功能覆盖 %0d / %0d",
                 seed, cycles, pushes, pops, cov.covered(), cov.N);
        $finish(0);
    end
endmodule
