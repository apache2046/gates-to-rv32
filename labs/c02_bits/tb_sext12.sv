`timescale 1ns/1ps
module tb_sext12;
    logic [11:0] imm;
    logic [31:0] y;
    int          errors = 0;

    sext12 dut (.*);

    // 期望值按“数值不变”来算：把 imm 当作 12 位有符号数，再转成 32 位
    task automatic check(input logic [11:0] t);
        logic signed [31:0] want;
        imm = t; #10;
        want = $signed(t);
        if (y !== want) begin
            if (errors < 4) $display("FAIL  imm=%h (%0d)  y=%h，期望 %h", t, $signed(t), y, want);
            errors++;
        end
    endtask

    initial begin
        check(12'h000); check(12'h001); check(12'h7ff);     // 0、1、最大正数 2047
        check(12'h800); check(12'hfff); check(12'hff8);     // 最小负数 -2048、-1、-8
        for (int i = 0; i < 200; i++) check(12'($urandom));
        if (errors != 0) $fatal(1, "sext12：%0d 组不对", errors);
        $display("PASS  sext12");
        $finish;
    end
endmodule
