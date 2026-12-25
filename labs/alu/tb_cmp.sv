// cmp 的测试台：8 位，65536 对输入全部试一遍。标准答案用语言自带的 == 和 <
`timescale 1ns/1ps
module tb_cmp;
    localparam int N = 8;

    logic [N-1:0] a, b;
    logic         eq, ltu, lt;
    int           bad_eq = 0, bad_ltu = 0, bad_lt = 0;

    cmp #(.N(N)) dut (.a(a), .b(b), .eq(eq), .ltu(ltu), .lt(lt));

    // 打印一对数的两种读法，以及比较器给出的答案
    task automatic show(input logic [N-1:0] va, input logic [N-1:0] vb);
        a = va; b = vb; #1;
        $display("  %h - %h = %h   无符号 %3d < %3d ：%b    有符号 %4d < %4d ：%b",
                 a, b, dut.diff, a, b, ltu, $signed(a), $signed(b), lt);
    endtask

    initial begin
        show(8'd5,   8'd7);
        show(8'd7,   8'd5);
        show(8'd100, 8'h9C);        // 100 和 -100：差超出了 8 位有符号数的范围
        show(8'h9C,  8'd100);
        for (int i = 0; i < 65536; i++) begin
            {a, b} = i[15:0];
            #1;
            if (eq  !== (a == b)) bad_eq++;
            if (ltu !== (a <  b)) bad_ltu++;
            if (lt  !== ($signed(a) < $signed(b))) begin
                if (bad_lt < 3)
                    $display("  a=%4d b=%4d：lt=%b，应当是 %b", $signed(a), $signed(b), lt, !lt);
                bad_lt++;
            end
        end
        if (bad_eq + bad_ltu + bad_lt != 0) begin
            $display("FAIL  cmp：65536 对里，eq 错 %0d 对，ltu 错 %0d 对，lt 错 %0d 对",
                     bad_eq, bad_ltu, bad_lt);
            $fatal(1);
        end
        $display("PASS  cmp：65536 对输入，三个结果全部正确");
        $finish;
    end
endmodule
