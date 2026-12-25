// 整数平方根的测试台。不用另一种算法求标准答案，直接验算：root² + rem 等于 x，而且 rem 不超过 2·root。
//   make sim-isqrt                    边界值加 2000 个随机数
//   make sim-isqrt PLUS=+all          把 0 – 65535 全部试一遍
//   make sim-isqrt PLUS=+x=2027       只算这一个
`timescale 1ns/1ps
module tb_isqrt;
    localparam int N = 16;

    logic           clk = 1'b0, rst = 1'b1, start = 1'b0, busy, done;
    logic [N-1:0]   x = '0;
    logic [N/2-1:0] root;
    logic [N/2:0]   rem;
    int             n = 2000, seed = 1, one, jobs = 0, bad = 0, cycles;

    isqrt #(.N(N)) dut (.clk, .rst, .start, .x, .busy, .done, .root, .rem);

    always #5 clk = ~clk;

    task automatic job(input int v);
        @(negedge clk);
        x = N'(v); start = 1'b1;
        @(negedge clk);
        start = 1'b0;
        x = 'x;
        cycles = 1;
        while (!done && cycles < 4 * N) begin
            @(negedge clk);
            cycles++;
        end
        jobs++;
        if (!done || int'(root) * int'(root) + int'(rem) !== v || int'(rem) > 2 * int'(root)) begin
            if (bad < 6) $display("  %0t ns：x = %0d，得到根 %0d、余数 %0d，可是 %0d² + %0d = %0d",
                                  $time, v, root, rem, root, rem, int'(root) * int'(root) + int'(rem));
            bad++;
        end
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        void'($value$plusargs("n=%d", n));
        void'($value$plusargs("seed=%d", seed));
        void'($urandom(seed));
        $dumpfile("build/isqrt.vcd");
        $dumpvars(0, tb_isqrt);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        if ($value$plusargs("x=%d", one)) begin
            job(one);
            $display("√%0d = %0d 余 %0d，用了 %0d 个周期", one, root, rem, cycles);
        end else if ($test$plusargs("all")) begin
            $dumpoff;
            for (int v = 0; v < 65536; v++) job(v);
        end else begin
            job(2027);
            $display("√2027 = %0d 余 %0d，用了 %0d 个周期", root, rem, cycles);
            $dumpoff;
            job(0); job(1); job(2); job(3); job(4); job(65535); job(65025); job(65024);
            for (int i = 0; i < n; i++) job($urandom_range(0, 65535));
        end
        if (bad != 0) begin
            $display("FAIL  isqrt：%0d 个数里有 %0d 个不对", jobs, bad);
            $fatal(1);
        end
        $display("PASS  isqrt：%0d 个数全对，每次 %0d 个周期", jobs, cycles);
        $finish;
    end
endmodule
