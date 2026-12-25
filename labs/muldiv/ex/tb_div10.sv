`timescale 1ns/1ps
// 65536 个输入全部试一遍
module tb_div10;
    logic [15:0] x, q;
    logic [3:0]  r;
    int          bad_q = 0, bad_r = 0;

    div10 dut (.x(x), .q(q), .r(r));

    initial begin
        for (int i = 0; i < 65536; i++) begin
            x = i[15:0];
            #1;
            if (int'(q) !== i / 10) begin
                if (bad_q < 2) $display("  %0d ÷ 10 的商得到 %0d，应当是 %0d", i, q, i / 10);
                bad_q++;
            end
            if (int'(r) !== i % 10) begin
                if (bad_r < 2) $display("  %0d ÷ 10 的余数得到 %0d，应当是 %0d", i, r, i % 10);
                bad_r++;
            end
        end
        if (bad_q + bad_r != 0) begin
            $display("FAIL  div10：65536 个输入里，商错 %0d 个，余数错 %0d 个", bad_q, bad_r);
            $fatal(1);
        end
        $display("PASS  div10：65536 个输入全部正确");
        $finish;
    end
endmodule
