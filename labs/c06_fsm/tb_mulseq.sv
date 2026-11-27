// 多周期乘法器的测试台：几组边界值，再加随机数。每做一次乘法，数一数用了几拍。
//   make sim-mulseq PLUS="+n=2000 +seed=1"
`timescale 1ns/1ps
module tb_mulseq;
    localparam int N = 16;

    logic           clk = 1'b0, rst = 1'b1, start = 1'b0, busy, done;
    logic [N-1:0]   a = '0, b = '0;
    logic [2*N-1:0] p;

    mulseq #(.N(N)) dut (.*);

    always #5 clk = ~clk;

    int unsigned rng;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    int n = 2000, seed = 1, errors = 0, total = 0, cycles = 0, max_cycles = 0;

    // 做一次乘法：给 start 一拍，等 done，核对结果
    task automatic mult(input logic [N-1:0] x, input logic [N-1:0] y);
        logic [2*N-1:0] want;
        int             k;
        want = {{N{1'b0}}, x} * {{N{1'b0}}, y};
        @(negedge clk);
        a = x; b = y; start = 1'b1;
        @(negedge clk);
        start = 1'b0;
        k = 1;
        while (!done && k < 4 * N) begin
            @(negedge clk);
            k++;
        end
        total++;
        cycles += k;
        if (k > max_cycles) max_cycles = k;
        if (!done) begin
            if (errors < 4) $display("FAIL  %0t：%0d × %0d，等了 %0d 拍也没等到 done", $time, x, y, k);
            errors++;
        end else if (p !== want) begin
            if (errors < 4) $display("FAIL  %0t：a = %h，b = %h（%b）：得到 %h，应为 %h", $time, x, y, y, p, want);
            errors++;
        end
    endtask

    initial begin
        void'($value$plusargs("n=%d", n));
        void'($value$plusargs("seed=%d", seed));
        rng = 32'h9E37_79B9 * (seed + 1);
        if ($test$plusargs("wave")) begin
            $dumpfile("build/mulseq.vcd");
            $dumpvars(0, tb_mulseq);
        end
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        mult(16'd13, 16'd11);
        if (errors == 0) $display("13 × 11 = %0d，用了 %0d 拍", p, max_cycles);
        mult(16'd0, 16'd12345);
        mult(16'd1, 16'd1);
        mult(16'hFFFF, 16'hFFFF);
        mult(16'h0003, 16'h0005);
        for (int i = 0; i < n; i++) mult(N'(rnd()), N'(rnd()));
        if (errors != 0) $fatal(1, "tb_mulseq：%0d 次乘法里有 %0d 次不对", total, errors);
        $display("PASS  mulseq：%0d 次乘法全对，每次 %0d 拍", total, max_cycles);
        $finish;
    end
endmodule
