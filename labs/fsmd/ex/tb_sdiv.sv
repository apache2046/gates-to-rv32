// 练习 sdiv 的测试台：位宽取 6，全部 4096 对数都试一遍；出错时先报哪一类错了
`timescale 1ns/1ps
module tb_sdiv;
    localparam int N   = 6;
    localparam int MIN = -(1 << (N - 1));       // 最小的负数：-32

    logic         clk = 1'b0, rst = 1'b1, start = 1'b0, busy, done;
    logic [N-1:0] a = '0, b = '0, q, r;
    int           cycles, wq, wr, kind, jobs = 0, total = 0, bad [6];
    string        names [6] = '{"正 ÷ 正", "正 ÷ 负", "负 ÷ 正", "负 ÷ 负", "除数是 0", "最小的负数 ÷ -1"};

    sdiv #(.N(N)) dut (.clk, .rst, .start, .a, .b, .busy, .done, .q, .r);

    always #5 clk = ~clk;

    task automatic div(input int x, input int y);
        @(negedge clk);
        a = N'(x); b = N'(y); start = 1'b1;
        @(negedge clk);
        start = 1'b0; a = 'x; b = 'x;
        cycles = 1;
        while (!done && cycles < 40) begin
            if (!busy) begin
                $display("FAIL  sdiv：%0d ÷ %0d，还没有 done，busy 就是 0", x, y);
                $fatal(1);
            end
            @(negedge clk);
            cycles++;
        end
        if (!done) begin
            $display("FAIL  sdiv：%0d ÷ %0d，等了 %0d 个周期也没有等到 done", x, y, cycles);
            $fatal(1);
        end
        jobs++;
        if (y == 0)                       begin kind = 4; wq = -1;   wr = x;     end
        else if (x == MIN && y == -1)     begin kind = 5; wq = MIN;  wr = 0;     end
        else begin kind = 2 * int'(x < 0) + int'(y < 0);  wq = x / y; wr = x % y; end
        if (int'($signed(q)) !== wq || int'($signed(r)) !== wr) begin
            if (bad[kind] == 0) $display("  %s：%0d ÷ %0d，得到 %0d 余 %0d，应当是 %0d 余 %0d",
                                         names[kind], x, y, $signed(q), $signed(r), wq, wr);
            bad[kind]++;
            total++;
        end
    endtask

    initial begin
        for (int i = 0; i < 6; i++) bad[i] = 0;
        $dumpfile("build/sdiv.vcd");
        $dumpvars(0, tb_sdiv);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        div(7, 2); div(7, -2); div(-7, 2); div(-7, -2); div(-7, 0); div(MIN, -1);
        $dumpoff;
        for (int x = MIN; x < -MIN; x++) for (int y = MIN; y < -MIN; y++) div(x, y);
        if (total != 0) begin
            $display("FAIL  sdiv：%0d 次里有 %0d 次不对", jobs, total);
            $fatal(1);
        end
        $display("PASS  sdiv：6 位的 4096 对数全对，每次 %0d 个周期", cycles);
        $finish;
    end
endmodule
