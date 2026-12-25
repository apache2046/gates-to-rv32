// 最大公约数的测试台：先做一道手工的（48 和 18），再做几组边界值和随机数。
// 标准答案用另一种算法求：辗转相除（取余数），和设计里的辗转相减不是一回事。
//   make sim-gcd PLUS="+n=500 +seed=7"
//   make sim-gcd PLUS="+a=48 +b=36" N=8     只做这一道，位宽换成 8
`timescale 1ns/1ps
module tb_gcd;
    parameter int N = 16;

    logic         clk = 1'b0, rst = 1'b1, start = 1'b0, busy, done;
    logic [N-1:0] a = '0, b = '0, g;
    int           n = 300, seed = 1, jobs = 0, cycles, longest = 0, p, q;
    int           limit = 70000;                // 最多等这么久。16 位最慢的一对是 65535 和 1，要减 65534 次

    gcd #(.N(N)) dut (.clk, .rst, .start, .a, .b, .busy, .done, .g);

    always #5 clk = ~clk;

    function automatic int euclid(input int p, input int q);
        int t;
        while (q != 0) begin
            t = p % q;
            p = q;
            q = t;
        end
        return p;
    endfunction

    // 做一次：给 start 一个周期，等 done，核对结果。cycles 是从收下操作数到 done 的周期数
    task automatic job(input logic [N-1:0] p, input logic [N-1:0] q);
        @(negedge clk);
        a = p; b = q; start = 1'b1;
        @(negedge clk);
        start = 1'b0;
        a = 'x; b = 'x;                         // 收下之后，输入变成什么都不该有影响
        cycles = 1;
        while (!done && cycles < limit) begin
            @(negedge clk);
            cycles++;
        end
        if (!done) begin
            $display("  gcd(%0d, %0d)：等了 %0d 个周期也没有等到 done", p, q, cycles);
            $display("FAIL  gcd：第 %0d 次没有结束", jobs + 1);
            $fatal(1);
        end
        if (int'(g) !== euclid(int'(p), int'(q))) begin
            $display("  gcd(%0d, %0d)：得到 %0d，应当是 %0d", p, q, g, euclid(int'(p), int'(q)));
            $display("FAIL  gcd：第 %0d 次结果不对", jobs + 1);
            $fatal(1);
        end
        jobs++;
        if (cycles > longest) longest = cycles;
    endtask

    // 约定里的另外两句话：正在算的时候再给 start，不许理会；结果要保持到下一次 start
    task automatic rude(input logic [N-1:0] x, input logic [N-1:0] y);
        logic [N-1:0] first_seen;
        @(negedge clk);
        a = x; b = y; start = 1'b1;
        @(negedge clk);
        while (busy && !done) begin
            start = ($urandom % 3 == 0);
            a = N'($urandom); b = N'($urandom);
            @(negedge clk);
            if (done) break;
        end
        start = 1'b0;
        while (!done) @(negedge clk);
        first_seen = g;
        if (first_seen !== N'(euclid(int'(x), int'(y)))) $fatal(1, "FAIL  gcd：正在算的时候又来了一个 start，结果就变了");
        repeat (4) @(negedge clk);
        if (g !== first_seen) $fatal(1, "FAIL  gcd：结果没有保持到下一次 start");
    endtask

    initial begin
        void'($value$plusargs("n=%d", n));
        void'($value$plusargs("seed=%d", seed));
        void'($value$plusargs("limit=%d", limit));
        void'($urandom(seed));
        $dumpfile("build/gcd.vcd");
        $dumpvars(0, tb_gcd);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        if ($value$plusargs("a=%d", p) && $value$plusargs("b=%d", q)) begin
            job(N'(p), N'(q));
            $display("PASS  gcd(%0d, %0d) = %0d，用了 %0d 个周期", p, q, g, cycles);
            $finish;
        end
        job(48, 18);
        $display("gcd(48, 18) = %0d，用了 %0d 个周期", g, cycles);
        repeat (2) @(negedge clk);
        $dumpoff;                               // 后面的不记波形，文件小得多
        job(1, 1);
        job(65535, 65535);
        job(17, 5);
        job(65535, 1);
        $display("gcd(65535, 1) = %0d，用了 %0d 个周期", g, cycles);
        for (int i = 0; i < n; i++) job(N'($urandom), N'($urandom));
        job(0, 5);
        job(5, 0);
        job(0, 0);
        repeat (200) rude(N'($urandom_range(1, 60)), N'($urandom_range(1, 60)));
        $display("PASS  gcd：%0d 次全对，最长的一次 %0d 个周期", jobs, longest);
        $finish;
    end
endmodule
