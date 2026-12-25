// shifter 的测试台：32 种移位量 × 三种移位，每种试 40 个数。标准答案一位一位地挪出来
`timescale 1ns/1ps
module tb_shifter;
    logic [31:0] d, y;
    logic [4:0]  shamt;
    logic        left, arith;
    int          bad = 0, total = 0;

    shifter dut (.d(d), .shamt(shamt), .left(left), .arith(arith), .y(y));

    // 移 n 位 = 重复 n 次“移 1 位”。慢，但一眼就能看出它是对的
    function automatic logic [31:0] model(input logic [31:0] v, input logic [4:0] n,
                                          input logic l, input logic s);
        model = v;
        for (int i = 0; i < int'(n); i++) begin
            if (l)      model = {model[30:0], 1'b0};
            else if (s) model = {model[31], model[31:1]};
            else        model = {1'b0, model[31:1]};
        end
    endfunction

    task automatic check(input logic [31:0] v, input logic [4:0] n, input logic l, input logic s);
        d = v; shamt = n; left = l; arith = s;
        #1;
        total++;
        if (y !== model(v, n, l, s)) begin
            if (bad < 4)
                $display("  d=%h shamt=%2d left=%b arith=%b：y=%h，应当是 %h",
                         d, shamt, left, arith, y, model(v, n, l, s));
            bad++;
        end
    endtask

    initial begin
        for (int n = 0; n < 32; n++)
            for (int m = 0; m < 4; m++) begin
                check(32'h8000_0001, n[4:0], m[1], m[0]);       // 只有两头是 1：哪一头出错都看得见
                check(32'hF0F0_1234, n[4:0], m[1], m[0]);
                check(32'h7FFF_FFFF, n[4:0], m[1], m[0]);
                repeat (37) check($urandom, n[4:0], m[1], m[0]);
            end
        if (bad != 0) begin
            $display("FAIL  shifter：%0d 组里错了 %0d 组", total, bad);
            $fatal(1);
        end
        d = 32'hF000_00F0; shamt = 5'd4;
        left = 1; arith = 0; #1; $display("  %h <<  4 = %h", d, y);
        left = 0; arith = 0; #1; $display("  %h >>  4 = %h", d, y);
        left = 0; arith = 1; #1; $display("  %h >>> 4 = %h", d, y);
        d = -32'sd37; shamt = 5'd2; #1;
        $display("  %0d >>> 2 = %0d，而 %0d / 4 = %0d",
                 $signed(d), $signed(y), $signed(d), $signed(d) / 4);
        $display("PASS  shifter：%0d 组全部正确", total);
        $finish;
    end
endmodule
