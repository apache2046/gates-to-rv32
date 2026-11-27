`timescale 1ns/1ps
module tb_seq101;
    logic       clk = 1'b0;
    logic       rst, din, hit;
    logic [2:0] last3;                  // 参考模型：最近送进去的三位
    int         hits = 0, errors = 0;

    seq101 dut (.*);

    always #5 clk = ~clk;

    // 送一位：下降沿改输入，上升沿被采样，沿后 1 ns 检查
    task automatic feed(input logic b);
        @(negedge clk) din = b;
        @(posedge clk); #1;
        last3 = {last3[1:0], b};
        if (hit !== (last3 == 3'b101)) begin
            $display("FAIL  %0t：最近三位 %b，hit=%b", $time, last3, hit);
            errors++;
        end
        if (hit) hits++;
    endtask

    initial begin
        $dumpfile("build/seq101.vcd");
        $dumpvars(0, tb_seq101);
        rst = 1'b1; din = 1'b0; last3 = 3'b000;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        // 一段手工挑的序列：1 0 1 0 1 1 0 0 1 0 1 —— 里面有 3 个 101（前两个重叠）
        feed(1); feed(0); feed(1); feed(0); feed(1); feed(1); feed(0); feed(0); feed(1); feed(0); feed(1);
        if (hits != 3) begin $display("FAIL  应命中 3 次，实际 %0d 次", hits); errors++; end
        // 再来 2000 位随机数
        repeat (2000) feed(1'($urandom));
        if (errors != 0) $fatal(1, "seq101：%0d 处不对", errors);
        $display("PASS  seq101：2011 位输入，命中 %0d 次", hits);
        $finish;
    end
endmodule
