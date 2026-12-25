// 一个组合环：en 为 1 时，a 是 b 取反，b 又等于 a，没有任何一组 0 / 1 能让两句话同时成立
`timescale 1ns/1ns
module tb_loop;
    logic en = 1'b0, a, b;

    always_comb a = ~(en & b);
    always_comb b = a;

    initial begin
        #10 $display("%0t ns  en=%b：a=%b b=%b", $time, en, a, b);
        en = 1'b1;
        #10 $display("%0t ns  en=%b：a=%b b=%b", $time, en, a, b);
        $finish(0);
    end
endmodule
