// psync 的测试台：四种快慢的组合，每种发 200 个脉冲，在对面一个一个地数
`timescale 1ns/1ps
module tb_psync;
    real  ta = 10.0, tb = 10.0;          // 两个时钟的周期（ns）
    logic clk_a = 1'b0, clk_b = 1'b0, rst_a = 1'b1, rst_b = 1'b1, pulse_a = 1'b0, pulse_b;
    int   errors = 0, sent, got, gap;

    psync dut (.*);

    always #(ta / 2) clk_a = ~clk_a;
    always #(tb / 2) clk_b = ~clk_b;
    always @(posedge clk_a) if (!rst_a && pulse_a) sent++;
    always @(posedge clk_b) if (!rst_b) begin
        if (pulse_b === 1'b1) got++;
        else if (pulse_b !== 1'b0) begin
            if (errors < 3) $display("  %0t ns：pulse_b = %b", $time, pulse_b);
            errors++;
        end
    end

    task automatic round(input real a, input real b);
        ta = a;
        tb = b;
        rst_a = 1'b1;
        rst_b = 1'b1;
        repeat (4) @(posedge clk_a);
        repeat (4) @(posedge clk_b);
        @(negedge clk_a) rst_a = 1'b0;
        @(negedge clk_b) rst_b = 1'b0;
        repeat (4) @(posedge clk_b);
        sent = 0;
        got  = 0;
        gap  = $rtoi(3.0 * b / a) + 1;               // 3 个 clk_b 周期，折成 clk_a 的周期数，往上取整
        for (int i = 0; i < 200; i++) begin
            @(negedge clk_a) pulse_a = 1'b1;
            @(negedge clk_a) pulse_a = 1'b0;
            repeat (gap - 1 + $urandom_range(3)) @(negedge clk_a);
        end
        repeat (6) @(posedge clk_b);
        #1;
        if (got != sent) begin
            $display("  clk_a %0.1f ns，clk_b %0.1f ns：发了 %0d 个脉冲，对面数到 %0d 个", a, b, sent, got);
            errors++;
        end
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/psync.vcd");
        $dumpvars(0, tb_psync);
        round(10.0, 33.0);                           // 快的发给慢的
        round(33.0, 10.0);                           // 慢的发给快的
        round(10.0, 10.7);                           // 差不多快，相位一点一点地滑
        round(10.0, 97.0);                           // 慢得多
        if (errors != 0) begin
            $display("FAIL  psync：%0d 处不对", errors);
            $fatal(1);
        end
        $display("PASS  psync：四种快慢各发 200 个脉冲，对面一个不多、一个不少");
        $finish;
    end
endmodule
