`timescale 1ns/1ps
// 单独看七段译码：把 0 – 15 每个编号点亮的样子画出来，数字 0 – 9 自动核对，其余的自己看
module tb_seg7;
    logic [3:0] code;
    logic [6:0] seg;
    logic [6:0] pic [16];
    int         bad = 0;

    localparam logic [6:0] DIGIT [10] = '{
        7'h3F, 7'h06, 7'h5B, 7'h4F, 7'h66, 7'h6D, 7'h7D, 7'h07, 7'h7F, 7'h6F
    };

    seg7 dut (.code(code), .seg(seg));

    // 一行画 8 个图案。seg = {g, f, e, d, c, b, a}
    task automatic draw(input int from);
        for (int i = from; i < from + 8; i++) $write("    %2d   ", i);
        $write("\n");
        for (int i = from; i < from + 8; i++) $write("   %s  ", pic[i][0] ? " __ " : "    ");
        $write("\n");
        for (int i = from; i < from + 8; i++)
            $write("   %s%s%s  ", pic[i][5] ? "|" : " ", pic[i][6] ? "__" : "  ",
                   pic[i][1] ? "|" : " ");
        $write("\n");
        for (int i = from; i < from + 8; i++)
            $write("   %s%s%s  ", pic[i][4] ? "|" : " ", pic[i][3] ? "__" : "  ",
                   pic[i][2] ? "|" : " ");
        $write("\n\n");
    endtask

    initial begin
        for (int i = 0; i < 16; i++) begin
            code = i[3:0];
            #1;
            pic[i] = seg;
            if (i < 10 && seg !== DIGIT[i]) bad++;
        end
        draw(0);
        draw(8);
        if (bad != 0) begin
            $display("FAIL  seg7：0 – 9 里有 %0d 个数字的图案不对", bad);
            $fatal(1);
        end
        $display("PASS  seg7：0 – 9 的图案都对");
        $finish;
    end
endmodule
