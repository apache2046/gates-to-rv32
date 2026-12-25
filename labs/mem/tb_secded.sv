// 纠错码的测试台：每个字，错一位的 39 种全部要改正，错两位的 741 种全部要报告
`timescale 1ns/1ps
module tb_secded;
    localparam int WORDS = 100;

    logic [31:0] d, q;
    logic [38:0] c, flip;
    logic        fixed, bad;
    int          ones, twos;
    int          silent, wrong;                     // 错两位却没有报告的次数；其中读出的数也不对的次数
    int          ex_i, ex_j;                        // 记下第一个“读错了还说改好了”的例子
    logic [31:0] ex_d, ex_q;

    secded_enc enc (.d(d), .c(c));
    secded_dec dec (.c(c ^ flip), .d(q), .fixed(fixed), .bad(bad));

    function automatic logic [31:0] word(input int n);
        case (n)                                    // 先试几个容易出事的，再随机
            0:       word = 32'h0000_0000;
            1:       word = 32'hffff_ffff;
            2:       word = 32'haaaa_aaaa;
            3:       word = 32'h0000_0001;
            4:       word = 32'h8000_0000;
            default: word = $urandom;
        endcase
    endfunction

    initial begin
        ones = 0; twos = 0; silent = 0; wrong = 0;
        for (int n = 0; n < WORDS; n++) begin       // 第一轮：不错，和错一位
            d    = word(n);
            flip = '0;
            #1;
            if (q !== d || fixed || bad) $fatal(1, "secded：%h 没有出错，读出 %h，fixed=%b bad=%b", d, q, fixed, bad);
            for (int i = 0; i < 39; i++) begin
                flip = 39'd1 << i;
                #1;
                if (q !== d || !fixed || bad)
                    $fatal(1, "secded：%h 的 %0d 号翻了，读出 %h，fixed=%b bad=%b", d, i, q, fixed, bad);
                ones++;
            end
        end
        $display("错一位：%0d 个字，每个 39 种，一共 %0d 次，全部改正", WORDS, ones);

        for (int n = 0; n < WORDS; n++) begin       // 第二轮：错两位，不许说成“改好了”
            d = word(n);
            for (int i = 0; i < 39; i++)
                for (int j = i + 1; j < 39; j++) begin
                    flip = (39'd1 << i) | (39'd1 << j);
                    #1;
                    twos++;
                    if (!bad || fixed) silent++;
                    if (!bad && q !== d) begin
                        if (wrong == 0) begin ex_i = i; ex_j = j; ex_d = d; ex_q = q; end
                        wrong++;
                    end
                end
        end
        if (silent != 0) begin
            $display("错两位：%0d 次里有 %0d 次没有报告，其中 %0d 次读出的数是错的", twos, silent, wrong);
            $fatal(1, "secded：%h 的 %0d 号和 %0d 号都翻了，读出 %h，却说已经改好", ex_d, ex_i, ex_j, ex_q);
        end
        $display("错两位：%0d 个字，每个 741 种，一共 %0d 次，全部报告", WORDS, twos);
        $display("PASS  secded");
        $finish;
    end
endmodule
