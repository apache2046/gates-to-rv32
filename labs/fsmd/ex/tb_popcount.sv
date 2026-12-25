// 练习 popcount 的测试台：个数要对，用的周期数也要对（最高的 1 在第 k 位，应当用 k + 3 个周期；x 是 0 时用 2 个）
`timescale 1ns/1ps
module tb_popcount;
    localparam int N = 16;

    logic         clk = 1'b0, rst = 1'b1, start = 1'b0, busy, done;
    logic [N-1:0] x = '0;
    logic [4:0]   cnt;
    int           cycles, want, need, jobs = 0;

    popcount #(.N(N)) dut (.clk, .rst, .start, .x, .busy, .done, .cnt);

    always #5 clk = ~clk;

    task automatic job(input logic [N-1:0] v);
        want = 0; need = 2;
        for (int i = 0; i < N; i++) if (v[i]) begin
            want++;
            need = i + 3;
        end
        @(negedge clk);
        x = v; start = 1'b1;
        @(negedge clk);
        start = 1'b0; x = 'x;
        cycles = 1;
        while (!done && cycles < 40) begin
            @(negedge clk);
            cycles++;
        end
        jobs++;
        if (!done) begin
            $display("FAIL  popcount：x = %b，等了 %0d 个周期也没有等到 done", v, cycles);
            $fatal(1);
        end
        if (int'(cnt) !== want) begin
            $display("FAIL  popcount：x = %b（第 %0d 次），得到 %0d，应当是 %0d", v, jobs, cnt, want);
            $fatal(1);
        end
        if (cycles != need) begin
            $display("FAIL  popcount：x = %b，个数对了，可是用了 %0d 个周期，应当是 %0d", v, cycles, need);
            $fatal(1);
        end
    endtask

    initial begin
        $dumpfile("build/popcount.vcd");
        $dumpvars(0, tb_popcount);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        job(16'b0000_0000_0000_1011);
        job(16'd0);
        job(16'hffff);
        job(16'h8000);
        for (int i = 0; i < 500; i++) job(16'($urandom) >> $urandom_range(0, 15));
        $display("PASS  popcount：%0d 次全对", jobs);
        $finish;
    end
endmodule
