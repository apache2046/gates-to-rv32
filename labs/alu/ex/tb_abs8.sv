// 练习 abs8 的测试台：256 个输入全部试一遍。标准答案用 32 位的整数算，不会溢出
`timescale 1ns/1ps
module tb_abs8;
    logic [7:0] a, y;
    logic       ovf;
    int         v, want, bad = 0;

    abs8 dut (.a(a), .y(y), .ovf(ovf));

    initial begin
        for (int i = 0; i < 256; i++) begin
            a = i[7:0];
            #1;
            v    = $signed(a);
            want = (v < 0) ? -v : v;
            if (y !== want[7:0] || ovf !== (want > 127)) begin
                if (bad < 4)
                    $display("  a=%h（%0d）：y=%h ovf=%b，应当是 y=%h ovf=%b",
                             a, v, y, ovf, want[7:0], want > 127);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  abs8：256 个输入里错了 %0d 个", bad);
            $fatal(1);
        end
        $display("PASS  abs8：256 个输入全部正确");
        $finish;
    end
endmodule
