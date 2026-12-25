// popcount 的测试台：32 位输入试不完，所以先试边界（全 0、全 1、只有一位），再试随机
`timescale 1ns/1ps
module tb_popcount;
    logic [31:0] d;
    logic [5:0]  n;
    int          bad = 0, total = 0;

    popcount dut (.d(d), .n(n));

    task automatic check(input logic [31:0] v);
        d = v;
        #1;
        total++;
        if (int'(n) != $countones(v)) begin
            if (bad < 3) $display("  d=%h：n=%0d，应当是 %0d", v, n, $countones(v));
            bad++;
        end
    endtask

    initial begin
        check(32'h0000_0000);
        check(32'hFFFF_FFFF);
        for (int i = 0; i < 32; i++) check(32'd1 << i);
        repeat (2000) check($urandom);
        if (bad != 0) begin
            $display("FAIL  popcount：%0d 组里有 %0d 组不对", total, bad);
            $fatal(1);
        end
        $display("PASS  popcount：%0d 组全部正确", total);
        $finish;
    end
endmodule
