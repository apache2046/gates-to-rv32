// 有符号和无符号混在一起：a 的四位是 1100，当有符号数读是 −4。问六遍“它比 2 小吗”
`timescale 1ns/1ps
module tb_mixed;
    logic        [3:0] a = 4'b1100;
    logic        [3:0] b = 4'b0010;
    logic signed [3:0] sa = 4'b1100;            // 声明时就说好是有符号数

    initial begin
        #1;
        $display("$signed(a) < $signed(b)   %b", $signed(a) < $signed(b));
        $display("$signed(a) < b            %b", $signed(a) < b);
        $display("$signed(a) < 4'd2         %b", $signed(a) < 4'd2);
        $display("$signed(a) < 4'sd2        %b", $signed(a) < 4'sd2);
        $display("sa < 2                    %b", sa < 2);
        $display("sa[3:0] < 2               %b", sa[3:0] < 2);
        $finish;
    end
endmodule
