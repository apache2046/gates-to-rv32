`timescale 1ns/1ps
module tb_shifter;
    logic [31:0] d, y;
    logic [4:0]  shamt;
    logic        left, arith;
    int          errors = 0;

    shifter dut (.*);

    // 参考答案直接用语言自带的三种移位运算符
    task automatic check(input logic [31:0] td, input logic [4:0] ts, input logic tl, input logic ta);
        logic [31:0] want;
        d = td; shamt = ts; left = tl; arith = ta; #1;
        if (tl)      want = td << ts;
        else if (ta) want = $signed(td) >>> ts;
        else         want = td >> ts;
        if (y !== want) begin
            if (errors < 4) $display("FAIL  d=%h shamt=%0d left=%b arith=%b  y=%h，期望 %h", td, ts, tl, ta, y, want);
            errors++;
        end
    endtask

    initial begin
        $dumpfile("build/shifter.vcd");
        $dumpvars(0, tb_shifter);
        // 每个移位量、每种方向都测，数据取几个有代表性的值再加随机数
        for (int s = 0; s < 32; s++)
            for (int m = 0; m < 4; m++) begin
                check(32'h8000_0001, s[4:0], m[1], m[0]);
                check(32'hF0F0_1234, s[4:0], m[1], m[0]);
                check(32'h7FFF_FFFF, s[4:0], m[1], m[0]);
                for (int k = 0; k < 20; k++) check($urandom, s[4:0], m[1], m[0]);
            end
        if (errors != 0) $fatal(1, "shifter：%0d 组不对", errors);
        d = 32'hF000_00F0; shamt = 5'd4;
        left = 1; arith = 0; #1; $display("%h <<  4 = %h", d, y);
        left = 0; arith = 0; #1; $display("%h >>  4 = %h", d, y);
        left = 0; arith = 1; #1; $display("%h >>> 4 = %h", d, y);
        $display("PASS  shifter：2944 组全部正确");
        $finish;
    end
endmodule
