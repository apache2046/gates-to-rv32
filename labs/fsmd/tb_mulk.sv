// mulk 的测试台：K = 1、2、4、8、16 五份并排，喂同样的数，积都要对，周期数都要等于 16 / K + 1
`timescale 1ns/1ps
module tb_mulk;
    localparam int N = 16;
    localparam int M = 5;

    logic           clk = 1'b0, rst = 1'b1, start = 1'b0;
    logic [N-1:0]   a = '0, b = '0;
    logic [M-1:0]   busy, done;
    logic [2*N-1:0] p [M];
    int             lat [M];
    int             n = 1000, bad = 0, cycles;

    for (genvar g = 0; g < M; g++) begin : g_k
        mulk #(.N(N), .K(1 << g)) dut (.clk, .rst, .start, .a, .b, .busy(busy[g]), .done(done[g]), .p(p[g]));
    end

    always #5 clk = ~clk;

    task automatic mult(input logic [N-1:0] x, input logic [N-1:0] y);
        for (int g = 0; g < M; g++) lat[g] = 0;
        @(negedge clk);
        a = x; b = y; start = 1'b1;
        @(negedge clk);
        start = 1'b0;
        a = 'x; b = 'x;
        cycles = 1;
        while (cycles < 20) begin
            for (int g = 0; g < M; g++) if (done[g] && lat[g] == 0) lat[g] = cycles;
            @(negedge clk);
            cycles++;
        end
        for (int g = 0; g < M; g++) begin
            if (p[g] !== {{N{1'b0}}, x} * {{N{1'b0}}, y} || lat[g] != (N >> g) + 1) begin
                if (bad < 4) $display("  K=%0d：%0d × %0d 得到 %0d，用了 %0d 个周期", 1 << g, x, y, p[g], lat[g]);
                bad++;
            end
        end
    endtask

    initial begin
        void'($value$plusargs("n=%d", n));
        $dumpfile("build/mulk.vcd");
        $dumpvars(0, tb_mulk);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        mult(16'd13, 16'd11);
        $dumpoff;
        mult(16'hffff, 16'hffff);
        for (int i = 0; i < n; i++) mult(N'($urandom), N'($urandom));
        if (bad != 0) begin
            $display("FAIL  mulk：有 %0d 次不对", bad);
            $fatal(1);
        end
        $display("PASS  mulk：%0d 次乘法全对，K = 1、2、4、8、16 各用 17、9、5、3、2 个周期", n + 2);
        $finish;
    end
endmodule
