// 练习 sext12 的测试台：4096 个输入全试
`timescale 1ns/1ps
module tb_sext12;
    logic [11:0] imm;
    logic [31:0] y;
    int          want, bad = 0;

    sext12 dut (.imm(imm), .y(y));

    initial begin
        for (int i = 0; i < 4096; i++) begin
            imm  = 12'(i);
            want = (i < 2048) ? i : i - 4096;           // 当有符号数读，应当是几
            #1;
            if (y !== 32'(want)) begin
                if (bad < 3) $display("  imm = %h（%0d）：y = %h，应当是 %h", imm, want, y, 32'(want));
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  sext12：4096 个输入里有 %0d 个不对", bad);
            $fatal(1);
        end
        $display("PASS  sext12：4096 个输入都对");
        $finish;
    end
endmodule
