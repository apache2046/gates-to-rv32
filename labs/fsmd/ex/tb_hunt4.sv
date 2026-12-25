// 找错之四的测试台：en 时有时无，每个周期都核对计数器的值。低半边绕四圈多一点就停。
//   make ex-hunt4            N = 16，三十多万个周期，不记波形
//   make ex-hunt4 N=4        一百来个周期，波形在 build/hunt4.vcd
`timescale 1ns/1ps
module tb_hunt4;
    parameter int N = 16;

    logic           clk = 1'b0, rst = 1'b1, en = 1'b0;
    logic [2*N-1:0] count, want = '0;
    int             steps = 0, cycles = 0, bad = 0;

    hunt4 #(.N(N)) dut (.clk, .rst, .en, .count);

    always #5 clk = ~clk;

    initial begin
        $timeformat(-9, 0, "", 0);
        if (N <= 8) begin
            $dumpfile("build/hunt4.vcd");
            $dumpvars(0, tb_hunt4);
        end
        repeat (2) @(negedge clk);
        rst = 1'b0;
        while (steps < 4 * (1 << N) + 10) begin
            en = ($urandom_range(0, 3) != 0);
            if (en) begin
                want = want + 1'b1;
                steps++;
            end
            @(negedge clk);
            cycles++;
            if (count !== want) begin
                if (bad < 4) $display("  %0t ns，计了 %0d 次：count = %h，应当是 %h", $time, steps, count, want);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  hunt4：%0d 个周期里有 %0d 个不对", cycles, bad);
            $fatal(1);
        end
        $display("PASS  hunt4：计了 %0d 次，%0d 个周期全对", steps, cycles);
        $finish;
    end
endmodule
