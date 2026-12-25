// alu4_bist 的测试：先确认平时它就是一个普通的 alu4，再让它自测一遍。
// alu4 可以换成改坏的网表（make bist CHIP=…），这时它应当自己报告“不通过”
`timescale 1ns/1ps
module tb_alu4_bist;
`ifndef GOLDEN
 `define GOLDEN 16'h0000
`endif
    logic        clk = 1'b0, rst = 1'b1, start = 1'b0, done, pass;
    logic [15:0] signature;
    logic [3:0]  a = 4'd9, b = 4'd5, y;
    logic [2:0]  op = 3'd1;
    logic        cout, zero;
    int          cycles = 0;

    alu4_bist #(.GOLDEN(`GOLDEN)) dut (.clk(clk), .rst(rst), .start(start),
                                       .done(done), .pass(pass), .signature(signature),
                                       .a(a), .b(b), .op(op), .y(y), .cout(cout), .zero(zero));
    always #5 clk = ~clk;

    initial begin
        if (!$test$plusargs("nodump")) begin
            $dumpfile("build/bist.vcd");
            $dumpvars(0, tb_alu4_bist);
        end
        repeat (2) @(negedge clk);
        rst = 1'b0;
        #1;
`ifndef BAD
        if (y !== 4'd4 || !cout) begin
            $display("FAIL  alu4_bist：平时算 9 - 5 得到 %0d", y);
            $fatal(1, "正常功能不对");
        end
`endif
        @(negedge clk) start = 1'b1;
        @(negedge clk) start = 1'b0;
        while (!done && cycles < 5000) begin
            @(negedge clk) cycles = cycles + 1;
        end
        $display("      自测用了 %0d 个周期，签名 %h，标准签名 %h", cycles, signature, 16'(`GOLDEN));
        if (!done) $fatal(1, "自测没有结束");
        if (pass) $display("PASS  自测通过");
        else begin
            $display("FAIL  自测不通过");
            $fatal(1, "这颗芯片是坏的");
        end
        $finish;
    end
endmodule
