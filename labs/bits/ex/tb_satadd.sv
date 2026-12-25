// 练习 satadd 的测试台：65536 种输入全试，把错误分成“该停在上面”“该停在下面”“不该动”三类
`timescale 1ns/1ps
module tb_satadd;
    logic [7:0] a, b, y;
    int         sum, want, kind, n [3], wrong [3], bad = 0;

    satadd dut (.a(a), .b(b), .y(y));

    initial begin
        for (int k = 0; k < 3; k++) begin n[k] = 0; wrong[k] = 0; end
        for (int i = -128; i < 128; i++)
            for (int j = -128; j < 128; j++) begin
                a = 8'(i); b = 8'(j);
                sum  = i + j;
                kind = (sum > 127) ? 0 : (sum < -128) ? 1 : 2;
                want = (kind == 0) ? 127 : (kind == 1) ? -128 : sum;
                #1;
                n[kind]++;
                if (y !== 8'(want)) begin
                    if (wrong[kind] == 0) $display("  %0d + %0d：y = %0d，应当是 %0d", i, j, $signed(y), want);
                    wrong[kind]++;
                    bad++;
                end
            end
        $display("  和大于 127：%5d 种，错 %0d 种", n[0], wrong[0]);
        $display("  和小于 -128：%4d 种，错 %0d 种", n[1], wrong[1]);
        $display("  装得下：%9d 种，错 %0d 种", n[2], wrong[2]);
        if (bad != 0) begin
            $display("FAIL  satadd：65536 种输入里有 %0d 种不对", bad);
            $fatal(1);
        end
        $display("PASS  satadd：65536 种输入都对");
        $finish;
    end
endmodule
