// seq101 的测试台：先送一段手工挑的序列，再送 2000 位随机数
`timescale 1ns/1ps
module tb_seq101;
    logic       clk = 1'b0;
    logic       rst, din, hit;
    logic [2:0] last3;                  // 参考模型：最近送进去的三位
    int         hits = 0, bad = 0;

    seq101 dut (.clk, .rst, .din, .hit);

    always #5 clk = ~clk;

    // 送一位：下降沿改输入，上升沿被采样，之后 1 ns 检查
    task automatic feed(input logic b);
        @(negedge clk) din = b;
        @(posedge clk); #1;
        last3 = {last3[1:0], b};
        if (hit !== (last3 == 3'b101)) begin
            if (bad < 4) $display("  %0t ns：最近三位是 %b，hit=%b", $time, last3, hit);
            bad++;
        end
        if (hit) hits++;
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/seq101.vcd");
        $dumpvars(0, tb_seq101);
        rst = 1'b1; din = 1'b0; last3 = 3'b000;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        // 1 0 1 0 1 1 0 0 1 0 1：里面有 3 个 1 0 1，前两个共用中间那个 1
        feed(1); feed(0); feed(1); feed(0); feed(1); feed(1);
        feed(0); feed(0); feed(1); feed(0); feed(1);
        $display("手工序列：命中 %0d 次", hits);
        repeat (2000) feed(1'($urandom));
        if (bad != 0) begin
            $display("FAIL  seq101：2011 位里有 %0d 位的 hit 不对", bad);
            $fatal(1);
        end
        $display("PASS  seq101：2011 位输入，命中 %0d 次，和参考模型一致", hits);
        $finish;
    end
endmodule
