// 逐位除法器的测试台：200 ÷ 7，几组边界值（包括除数为 0），再加随机数。
//   make sim-divseq PLUS="+n=2000 +seed=1"
//   make sim-divseq PLUS="+a=200 +b=7" N=8     只做这一道，位宽换成 8
`timescale 1ns/1ps
module tb_divseq;
    parameter int N = 16;

    logic         clk = 1'b0, rst = 1'b1, start = 1'b0, busy, done;
    logic [N-1:0] a = '0, b = '0, q, r, want_q, want_r;
    int           n = 2000, seed = 1, jobs = 0, bad = 0, cycles, one_a, one_b;

    divseq #(.N(N)) dut (.clk, .rst, .start, .a, .b, .busy, .done, .q, .r);

    always #5 clk = ~clk;

    task automatic div(input logic [N-1:0] x, input logic [N-1:0] y);
        @(negedge clk);
        a = x; b = y; start = 1'b1;
        @(negedge clk);
        start = 1'b0;
        a = 'x; b = 'x;
        cycles = 1;
        while (!done && cycles < 4 * N) begin
            @(negedge clk);
            cycles++;
        end
        jobs++;
        want_q = (y == '0) ? '1 : x / y;
        want_r = (y == '0) ? x  : x % y;
        if (!done || q !== want_q || r !== want_r) begin
            if (bad < 4) $display("  %0t ns：%0d ÷ %0d，得到 %0d 余 %0d，应当是 %0d 余 %0d",
                                  $time, x, y, q, r, want_q, want_r);
            bad++;
        end
    endtask

    // 约定里的另外两句话：正在算的时候再给 start，不许理会；结果要保持到下一次 start
    task automatic rude(input logic [N-1:0] x, input logic [N-1:0] y);
        logic [2*N-1:0] first_seen;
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
        first_seen = {q, r};
        if (first_seen !== {(y == '0) ? '1 : N'(x / y), (y == '0) ? x : N'(x % y)}) $fatal(1, "FAIL  divseq：正在算的时候又来了一个 start，结果就变了");
        repeat (4) @(negedge clk);
        if ({q, r} !== first_seen) $fatal(1, "FAIL  divseq：结果没有保持到下一次 start");
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        void'($value$plusargs("n=%d", n));
        void'($value$plusargs("seed=%d", seed));
        void'($urandom(seed));
        $dumpfile("build/divseq.vcd");
        $dumpvars(0, tb_divseq);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        if ($value$plusargs("a=%d", one_a) && $value$plusargs("b=%d", one_b)) begin
            div(N'(one_a), N'(one_b));
            $display("%0d ÷ %0d = %0d 余 %0d，用了 %0d 个周期", one_a, one_b, q, r, cycles);
            if (bad != 0) $fatal(1, "FAIL  divseq");
            $display("PASS  divseq");
            $finish;
        end
        div(N'(200), N'(7));
        $display("200 ÷ 7 = %0d 余 %0d，用了 %0d 个周期", q, r, cycles);
        div(N'(1234), N'(0));
        $display("1234 ÷ 0：商 %h，余数 %0d", q, r);
        $dumpoff;
        div(N'(0), N'(9));
        div('1, N'(1));
        div('1, '1);
        div('1, {1'b1, {(N-1){1'b0}}});
        div({1'b0, {(N-1){1'b1}}}, {1'b1, {(N-1){1'b0}}});
        for (int i = 0; i < n; i++) begin
            // 一半的除数很小：不然商几乎总是 0 或 1，试不出什么
            if ($urandom_range(0, 1) == 0) div(N'($urandom), N'($urandom_range(1, 300)));
            else                           div(N'($urandom), N'($urandom));
        end
        if (bad != 0) begin
            $display("FAIL  divseq：%0d 次除法里有 %0d 次不对", jobs, bad);
            $fatal(1);
        end
        repeat (200) rude(N'($urandom), N'($urandom_range(1, 300)));
        $display("PASS  divseq：%0d 次除法全对，每次 %0d 个周期", jobs, cycles);
        $finish;
    end
endmodule
