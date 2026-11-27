`timescale 1ns/1ps
module tb_rise;
    logic clk = 1'b0;
    logic rst, d, pulse;
    int   errors = 0;

    rise dut (.*);

    always #5 clk = ~clk;

    // 在下降沿加一拍输入；输出是组合逻辑，过 1 ns 就可以检查
    task automatic step(input logic td, input logic want);
        @(negedge clk) d = td;
        #1;
        if (pulse !== want) begin
            $display("FAIL  %0t：d=%b  pulse=%b，期望 %b", $time, d, pulse, want);
            errors++;
        end
    endtask

    initial begin
        $dumpfile("build/rise.vcd");
        $dumpvars(0, tb_rise);
        rst = 1'b1; d = 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        step(0, 0);
        step(1, 1);      // 0 → 1：出一个脉冲
        step(1, 0);      // 一直是 1：没有脉冲
        step(1, 0);
        step(0, 0);      // 1 → 0：没有脉冲
        step(1, 1);      // 又一次 0 → 1
        step(0, 0);
        step(0, 0);
        if (errors != 0) $fatal(1, "rise：%0d 拍不对", errors);
        $display("PASS  rise");
        $finish;
    end
endmodule
