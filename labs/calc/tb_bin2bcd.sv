`timescale 1ns/1ps
// 单独测二进制变十进制：65536 个输入全部试一遍。标准答案用除以 10 取余数，一位一位地算
module tb_bin2bcd;
    logic [15:0]     bin;
    logic [4:0][3:0] bcd;
    int              bad = 0, rest;

    bin2bcd dut (.bin(bin), .bcd(bcd));

    initial begin
        for (int i = 0; i < 65536; i++) begin
            bin = i[15:0];
            #1;
            rest = i;
            for (int d = 0; d < 5; d++) begin
                if (int'(bcd[d]) !== rest % 10) begin
                    if (bad < 3)
                        $display("  %0d 的第 %0d 位（个位是第 0 位）应当是 %0d，现在是 %0d",
                                 i, d, rest % 10, bcd[d]);
                    bad++;
                end
                rest = rest / 10;
            end
        end
        if (bad != 0) begin
            $display("FAIL  bin2bcd：65536 个输入，一共错了 %0d 位数字", bad);
            $fatal(1);
        end
        $display("PASS  bin2bcd：65536 个输入全部正确");
        $finish;
    end
endmodule
