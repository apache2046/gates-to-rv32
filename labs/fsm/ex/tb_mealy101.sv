// mealy101 的测试台。Mealy 的输出是组合逻辑：输入加上去 1 ns 就该有结果，不等时钟沿
`timescale 1ns/1ps
module tb_mealy101;
    logic       clk = 1'b0;
    logic       rst, din, hit;
    logic [1:0] last2;                  // 参考模型：这一位之前已经送进去的两位
    int         hits = 0, bad = 0;

    mealy101 dut (.clk, .rst, .din, .hit);

    always #5 clk = ~clk;

    task automatic feed(input logic b);
        @(negedge clk) din = b;
        #1;
        if (hit !== ({last2, b} == 3'b101)) begin
            if (bad < 4) $display("  %0t ns：前两位是 %b，这一位是 %b，hit=%b", $time, last2, b, hit);
            bad++;
        end
        if (hit) hits++;
        @(posedge clk);
        last2 = {last2[0], b};
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/mealy101.vcd");
        $dumpvars(0, tb_mealy101);
        rst = 1'b1; din = 1'b0; last2 = 2'b00;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        feed(1); feed(0); feed(1); feed(0); feed(1); feed(1);
        feed(0); feed(0); feed(1); feed(0); feed(1);
        repeat (2000) feed(1'($urandom));
        if (bad != 0) begin
            $display("FAIL  mealy101：2011 位里有 %0d 位的 hit 不对", bad);
            $fatal(1);
        end
        $display("PASS  mealy101：2011 位输入，命中 %0d 次", hits);
        $finish;
    end
endmodule
