`timescale 1ns/1ps
module tb_dff;
    logic clk = 1'b0;
    logic d, q;

    dff dut (.*);

    always #5 clk = ~clk;        // 周期 10 ns：5、15、25 … ns 是上升沿

    initial begin
        $dumpfile("build/dff.vcd");
        $dumpvars(0, tb_dff);
        d = 1'b0;
        #12 d = 1'b1;            // 12 ns：上升沿（15 ns）之前改好 → 15 ns 被采到
        #6  d = 1'b0;            // 18 ns：两个沿之间改回 0
        #4  d = 1'b1;            // 22 ns
        #1  d = 1'b0;            // 23 ns：在下一个沿之前又变回去 → 这个窄脉冲不会被看到
        #9  d = 1'b1;            // 32 ns
        #20 d = 1'b0;            // 52 ns
        #13;
        $display("PASS  dff（请对照波形）");
        $finish;
    end

    // 每个上升沿之后 1 ns，q 应当等于沿到来前一刻的 d
    logic d_before;
    always @(posedge clk) begin
        d_before = d;
        #1 if (q !== d_before) $fatal(1, "%0t：q=%b，沿之前 d=%b", $time, q, d_before);
    end
endmodule
