// maj3 的测试台：8 种输入全部试一遍。标准答案用“数一数有几票”得到，和设计里的写法无关
`timescale 1ns/1ps
module tb_maj3;
    logic a, b, c, y, want;
    int   votes, bad = 0;

    maj3 dut (.a(a), .b(b), .c(c), .y(y));

    initial begin
        $dumpfile("build/maj3.vcd");
        $dumpvars(0, tb_maj3);
        for (int i = 0; i < 8; i++) begin
            {a, b, c} = i[2:0];
            votes = 0;
            if (a) votes++;
            if (b) votes++;
            if (c) votes++;
            want = votes >= 2;
            #10;
            if (y !== want) begin
                $display("  a=%b b=%b c=%b：y=%b，应当是 %b", a, b, c, y, want);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  maj3：8 种输入里有 %0d 种不对", bad);
            $fatal(1);
        end
        $display("PASS  maj3：8 种输入全部正确");
        $finish;
    end
endmodule
