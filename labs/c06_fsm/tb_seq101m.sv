`timescale 1ns/1ps
module tb_seq101m;
    logic       clk = 1'b0;
    logic       rst, din, hit;
    logic [1:0] last2;                  // 这一拍之前已经送进去的两位
    int         hits = 0, errors = 0;

    seq101m dut (.*);

    always #5 clk = ~clk;

    // Mealy 输出是组合逻辑：输入加上去 1 ns 后就该有结果，不用等时钟沿
    task automatic feed(input logic b);
        @(negedge clk) din = b;
        #1;
        if (hit !== ({last2, b} == 3'b101)) begin
            if (errors < 4) $display("FAIL  %0t：前两位 %b，这一位 %b，hit=%b", $time, last2, b, hit);
            errors++;
        end
        if (hit) hits++;
        @(posedge clk);
        last2 = {last2[0], b};
    endtask

    initial begin
        $dumpfile("build/seq101m.vcd");
        $dumpvars(0, tb_seq101m);
        rst = 1'b1; din = 1'b0; last2 = 2'b00;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        feed(1); feed(0); feed(1); feed(0); feed(1); feed(1); feed(0); feed(0); feed(1); feed(0); feed(1);
        repeat (2000) feed(1'($urandom));
        if (errors != 0) $fatal(1, "seq101m：%0d 处不对", errors);
        $display("PASS  seq101m：命中 %0d 次", hits);
        $finish;
    end
endmodule
