// 练习 avg 的测试台：65536 种输入全试
`timescale 1ns/1ps
module tb_avg;
    logic [7:0] a, b, y;
    int         bad = 0;

    avg dut (.a(a), .b(b), .y(y));

    initial begin
        for (int i = 0; i < 256; i++)
            for (int j = 0; j < 256; j++) begin
                a = 8'(i); b = 8'(j);
                #1;
                if (y !== 8'((i + j) / 2)) begin
                    if (bad < 3) $display("  a = %0d，b = %0d：y = %0d，应当是 %0d", a, b, y, (i + j) / 2);
                    bad++;
                end
            end
        if (bad != 0) begin
            $display("FAIL  avg：65536 种输入里有 %0d 种不对", bad);
            $fatal(1);
        end
        $display("PASS  avg：65536 种输入都对");
        $finish;
    end
endmodule
