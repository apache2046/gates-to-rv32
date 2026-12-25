// 找错之一的测试台：先送四组简单的数，再送随机数
`timescale 1ns/1ps
module tb_hunt1;
    logic        clk = 1'b0, rst = 1'b1, in_valid = 1'b0, sum_valid;
    logic [7:0]  in_data = 8'd0;
    logic [10:0] sum;
    int          want, groups = 0, bad = 0, answers = 0, got;

    hunt1 dut (.clk, .rst, .in_valid, .in_data, .sum_valid, .sum);

    always #5 clk = ~clk;

    always @(posedge clk) begin
        #1;
        if (sum_valid) begin
            answers++;
            got = int'(sum);
        end
    end

    task automatic put(input int v, input int gap);
        @(negedge clk);
        in_valid = 1'b1; in_data = 8'(v);
        @(negedge clk);
        if (gap > 0) begin
            in_valid = 1'b0; in_data = 'x;
            repeat (gap - 1) @(negedge clk);
        end
    endtask

    // 送一组：k < 0 时是随机数，否则 8 个字节都是 k
    task automatic group(input int k, input int maxgap);
        int v;
        want = 0;
        groups++;
        for (int i = 0; i < 8; i++) begin
            v = (k < 0) ? $urandom_range(0, 255) : k;
            want += v;
            put(v, $urandom_range(1, 1 + maxgap));
        end
        repeat (2) @(negedge clk);
        if (answers != groups || got != want) begin
            if (bad < 4) $display("  第 %0d 组：报了 %0d，应当是 %0d", groups, got, want);
            bad++;
        end
    endtask

    initial begin
        $dumpfile("build/hunt1.vcd");
        $dumpvars(0, tb_hunt1);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        group(1, 0); group(2, 0); group(3, 0); group(10, 0);
        for (int i = 0; i < 100; i++) group(-1, 3);
        // 一个接一个，中间没有空：连送两组，只看第二组
        want = 0;
        for (int i = 0; i < 16; i++) begin
            @(negedge clk);
            in_valid = 1'b1; in_data = 8'(i * 7);
            if (i >= 8) want += i * 7;
        end
        @(negedge clk) in_valid = 1'b0;
        repeat (2) @(negedge clk);
        groups += 2;
        if (got != want) begin
            if (bad < 4) $display("  连着送的两组，第二组报了 %0d，应当是 %0d", got, want);
            bad++;
        end
        if (bad != 0) begin
            $display("FAIL  hunt1：%0d 组里有 %0d 组不对", groups, bad);
            $fatal(1);
        end
        $display("PASS  hunt1：%0d 组全对", groups);
        $finish;
    end
endmodule
