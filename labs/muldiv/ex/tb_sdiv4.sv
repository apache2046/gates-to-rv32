`timescale 1ns/1ps
// 65536 个输入全部试一遍，标准答案用语言自带的 /，它朝 0 取整
module tb_sdiv4;
    logic signed [15:0] a, y;
    int                 v, bad = 0;

    sdiv4 dut (.a(a), .y(y));

    initial begin
        for (int i = -32768; i < 32768; i++) begin
            a = i[15:0];
            v = i / 4;
            #1;
            if (y !== v[15:0]) begin
                if (bad < 4) $display("  %0d ÷ 4 得到 %0d，应当是 %0d", i, y, v);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  sdiv4：65536 个输入里错了 %0d 个", bad);
            $fatal(1);
        end
        $display("PASS  sdiv4：65536 个输入全部正确");
        $finish;
    end
endmodule
