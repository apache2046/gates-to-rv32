// 练习 bswap32 的测试台
`timescale 1ns/1ps
module tb_bswap32;
    logic [31:0] x, y, want;
    int          bad = 0;

    bswap32 dut (.x(x), .y(y));

    initial begin
        for (int i = 0; i < 500; i++) begin
            x = (i == 0) ? 32'h11223344 : $urandom;
            for (int k = 0; k < 4; k++) want[8 * k +: 8] = x[8 * (3 - k) +: 8];
            #1;
            if (y !== want) begin
                if (bad < 3) $display("  x = %h：y = %h，应当是 %h", x, y, want);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  bswap32：500 个输入里有 %0d 个不对", bad);
            $fatal(1);
        end
        $display("PASS  bswap32：500 个输入都对");
        $finish;
    end
endmodule
