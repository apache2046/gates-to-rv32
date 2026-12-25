// 练习 cmp8 的测试台：65536 对输入 × 8 种 cond，全部试一遍
`timescale 1ns/1ps
module tb_cmp8;
    logic [7:0] a, b;
    logic [2:0] cond;
    logic       take, want;
    int         bad [8] = '{0, 0, 0, 0, 0, 0, 0, 0};
    int         total = 0;

    cmp8 dut (.a(a), .b(b), .cond(cond), .take(take));

    initial begin
        for (int i = 0; i < 65536 * 8; i++) begin
            {cond, a, b} = i[18:0];
            #1;
            case (cond)
                3'b000:  want = (a == b);
                3'b001:  want = (a != b);
                3'b100:  want = ($signed(a) <  $signed(b));
                3'b101:  want = ($signed(a) >= $signed(b));
                3'b110:  want = (a <  b);
                3'b111:  want = (a >= b);
                default: want = 1'b0;
            endcase
            if (take !== want) begin
                if (bad[cond] == 0)
                    $display("  cond=%b 第一次出错：a=%h（%0d） b=%h（%0d），take=%b，应当是 %b",
                             cond, a, $signed(a), b, $signed(b), take, want);
                bad[cond]++;
                total++;
            end
        end
        if (total != 0) begin
            for (int c = 0; c < 8; c++)
                if (bad[c] != 0) $display("  cond=%b 共错 %0d 对", c[2:0], bad[c]);
            $display("FAIL  cmp8：524288 组里错了 %0d 组", total);
            $fatal(1);
        end
        $display("PASS  cmp8：六种条件，524288 组全部正确");
        $finish;
    end
endmodule
