// gray 的测试台。前两条直接检查格雷码的定义，没有写出公式；第三条检查转过去再转回来
`timescale 1ns/1ps
module tb_gray;
    logic [3:0]  bin, g, g_in, bin_out, last;
    logic [15:0] seen = 16'd0;
    int          bad = 0;

    gray dut (.bin(bin), .g(g), .g_in(g_in), .bin_out(bin_out));

    initial begin
        for (int i = 0; i <= 16; i++) begin         // 多走一步，回到 0，检查首尾也只差一位
            bin = i[3:0];
            #5;
            g_in = g;
            #5;
            if (i > 0 && $countones(g ^ last) != 1) begin
                if (bad < 4) $display("  bin %0d → %0d：格雷码 %b → %b，应当恰好变一位", (i - 1) & 15, bin, last, g);
                bad++;
            end
            if (i == 0 && g !== 4'b0000) begin
                $display("  bin 0 应当转成 0000，得到 %b", g);
                bad++;
            end
            if (bin_out !== bin) begin
                if (bad < 4) $display("  格雷码 %b 转回来得到 %0d，应当是 %0d", g_in, bin_out, bin);
                bad++;
            end
            if (i < 16) seen[g] = 1'b1;
            last = g;
        end
        if (seen !== 16'hFFFF) begin
            $display("  16 个数没有得到 16 个不同的码");
            bad++;
        end
        // 格雷码有很多种，这里要的是最常用的那一种（反射码），用三个点把它定下来
        bin = 4'd3; #1; if (g !== 4'b0010) begin $display("  bin 3 应当转成 0010，得到 %b", g); bad++; end
        bin = 4'd6; #1; if (g !== 4'b0101) begin $display("  bin 6 应当转成 0101，得到 %b", g); bad++; end
        bin = 4'd9; #1; if (g !== 4'b1101) begin $display("  bin 9 应当转成 1101，得到 %b", g); bad++; end
        if (bad != 0) begin
            $display("FAIL  gray：有 %0d 处不对", bad);
            $fatal(1);
        end
        $display("PASS  gray：相邻两个码都只差一位，转过去再转回来也没有变");
        $finish;
    end
endmodule
