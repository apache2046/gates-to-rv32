// 练习 field 的测试台：每一种合法的 start 和 len 都试，每种 20 个随机数
`timescale 1ns/1ps
module tb_field;
    logic [31:0] word, y, want;
    logic [4:0]  start;
    logic [5:0]  len;
    int          tries = 0, bad = 0;

    field dut (.word(word), .start(start), .len(len), .y(y));

    initial begin
        for (int s = 0; s < 32; s++)
            for (int l = 1; s + l <= 32; l++)
                for (int k = 0; k < 20; k++) begin
                    word = $urandom; start = 5'(s); len = 6'(l);
                    // 一位一位地拼：段里的照抄，段外的都是符号位
                    for (int i = 0; i < 32; i++) want[i] = (i < l) ? word[s + i] : word[s + l - 1];
                    #1;
                    tries++;
                    if (y !== want) begin
                        if (bad < 4) $display("  word = %h，start = %0d，len = %0d：y = %h，应当是 %h", word, start, len, y, want);
                        bad++;
                    end
                end
        if (bad != 0) begin
            $display("FAIL  field：%0d 次里有 %0d 次不对", tries, bad);
            $fatal(1);
        end
        $display("PASS  field：%0d 次都对", tries);
        $finish;
    end
endmodule
