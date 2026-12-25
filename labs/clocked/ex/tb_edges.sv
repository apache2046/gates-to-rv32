// edges 的测试台。输出是组合逻辑，后面的寄存器会在上升沿采它，所以在每个上升沿的前一刻核对
`timescale 1ns/1ps
module tb_edges;
    logic clk = 1'b0;
    logic rst, d, rise, fall, both;
    int   errors = 0;

    edges dut (.clk(clk), .rst(rst), .d(d), .rise(rise), .fall(fall), .both(both));

    always #5 clk = ~clk;

    task automatic step(input logic v, input logic want_r, input logic want_f);
        d = v;
        #4;                              // 离上升沿还有 1 ns：组合逻辑早就稳定了
        if (rise !== want_r || fall !== want_f || both !== (want_r | want_f)) begin
            $display("  %0t ns：d=%b，rise fall both = %b %b %b，应当是 %b %b %b",
                     $time, d, rise, fall, both, want_r, want_f, want_r | want_f);
            errors++;
        end
        @(negedge clk);
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/edges.vcd");
        $dumpvars(0, tb_edges);
        rst = 1'b1; d = 1'b0;
        @(negedge clk); rst = 1'b0;
        //   d     rise  fall
        step(1'b0, 1'b0, 1'b0);
        step(1'b1, 1'b1, 1'b0);          // 0 → 1
        step(1'b1, 1'b0, 1'b0);          // 一直是 1：没有脉冲
        step(1'b1, 1'b0, 1'b0);
        step(1'b0, 1'b0, 1'b1);          // 1 → 0
        step(1'b0, 1'b0, 1'b0);
        step(1'b1, 1'b1, 1'b0);          // 只高一个周期
        step(1'b0, 1'b0, 1'b1);
        step(1'b1, 1'b1, 1'b0);
        step(1'b1, 1'b0, 1'b0);
        if (errors != 0) begin
            $display("FAIL  edges：10 个周期里有 %0d 个不对", errors);
            $fatal(1);
        end
        $display("PASS  edges：每次变化正好一个脉冲");
        $finish;
    end
endmodule
