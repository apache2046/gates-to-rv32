// 逐位乘法器的测试台：13 × 11，几组边界值，再加随机数。每次核对积，也核对用了几个周期都一样。
//   make sim-mulseq PLUS="+n=2000 +seed=1"
//   make sim-mulseq PLUS="+a=13 +b=11" N=8     只做这一道，位宽换成 8
`timescale 1ns/1ps
module tb_mulseq;
    parameter int N = 16;

    logic           clk = 1'b0, rst = 1'b1, start = 1'b0, busy, done;
    logic [N-1:0]   a = '0, b = '0;
    logic [2*N-1:0] p, want;
    int             n = 2000, seed = 1, jobs = 0, bad = 0, cycles, first, one_a, one_b;

    mulseq #(.N(N)) dut (.clk, .rst, .start, .a, .b, .busy, .done, .p);

    always #5 clk = ~clk;

    // 做一次乘法：给 start 一个周期，等 done，核对结果
    task automatic mult(input logic [N-1:0] x, input logic [N-1:0] y);
        @(negedge clk);
        a = x; b = y; start = 1'b1;
        @(negedge clk);
        start = 1'b0;
        a = 'x; b = 'x;                     // 收下之后，输入变成什么都不该有影响
        cycles = 1;
        while (!done && cycles < 4 * N) begin
            @(negedge clk);
            cycles++;
        end
        jobs++;
        want = {{N{1'b0}}, x} * {{N{1'b0}}, y};
        if (!done) begin
            if (bad < 4) $display("  %0t ns：a=%h b=%h，等了 %0d 个周期也没有等到 done", $time, x, y, cycles);
            bad++;
        end else if (p !== want) begin
            if (bad < 4) $display("  %0t ns：a=%h b=%h，得到 %h，应当是 %h", $time, x, y, p, want);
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
        first_seen = p;
        if (first_seen !== {{N{1'b0}}, x} * {{N{1'b0}}, y}) $fatal(1, "FAIL  mulseq：正在算的时候又来了一个 start，结果就变了");
        repeat (4) @(negedge clk);
        if (p !== first_seen) $fatal(1, "FAIL  mulseq：结果没有保持到下一次 start");
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        void'($value$plusargs("n=%d", n));
        void'($value$plusargs("seed=%d", seed));
        void'($urandom(seed));
        $dumpfile("build/mulseq.vcd");
        $dumpvars(0, tb_mulseq);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        if ($value$plusargs("a=%d", one_a) && $value$plusargs("b=%d", one_b)) begin
            mult(N'(one_a), N'(one_b));
            $display("%0d × %0d = %0d，用了 %0d 个周期", one_a, one_b, p, cycles);
            if (bad != 0) $fatal(1, "FAIL  mulseq");
            $display("PASS  mulseq");
            $finish;
        end
        mult(N'(13), N'(11));
        first = cycles;
        $display("13 × 11 = %0d，用了 %0d 个周期", p, cycles);
        mult(N'(1), N'(1));
        mult('1, '1);
        repeat (2) @(negedge clk);
        $dumpoff;                           // 后面的随机数不记波形
        mult(N'(0), N'(12345));
        mult(N'(12345), N'(0));
        mult({1'b1, {(N-1){1'b0}}}, {1'b1, {(N-1){1'b0}}});
        for (int i = 0; i < n; i++) begin
            mult(N'($urandom), N'($urandom));
            if (cycles != first) bad++;
        end
        if (bad != 0) begin
            $display("FAIL  mulseq：%0d 次乘法里有 %0d 次不对", jobs, bad);
            $fatal(1);
        end
        repeat (200) rude(N'($urandom), N'($urandom));
        $display("PASS  mulseq：%0d 次乘法全对，每次 %0d 个周期", jobs, first);
        $finish;
    end
endmodule
