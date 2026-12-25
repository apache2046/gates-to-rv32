// 练习 clz32 的测试台：最高的那个 1 依次放在每一位上，它下面的位随便填
`timescale 1ns/1ps
module tb_clz32;
    logic [31:0] a;
    logic [5:0]  n;
    int          bad = 0, total = 0;

    clz32 dut (.a(a), .n(n));

    task automatic check(input logic [31:0] v, input int want);
        a = v;
        #1;
        total++;
        if (n !== want[5:0]) begin
            if (bad < 5) $display("  a=%h：n=%0d，应当是 %0d", a, n, want);
            bad++;
        end
    endtask

    initial begin
        check(32'd0, 32);
        for (int k = 0; k < 32; k++) begin
            check(32'h8000_0000 >> k, k);                                   // 只有这一个 1
            check(32'hFFFF_FFFF >> k, k);                                   // 下面全是 1
            repeat (50) check((32'h8000_0000 | $urandom) >> k, k);          // 下面随便
        end
        if (bad != 0) begin
            $display("FAIL  clz32：%0d 组里错了 %0d 组", total, bad);
            $fatal(1);
        end
        $display("PASS  clz32：%0d 组全部正确", total);
        $finish;
    end
endmodule
