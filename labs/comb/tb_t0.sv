// always @* 和 always_comb 的一处差别：块里一个输入信号都没有读，它还会不会执行？
`timescale 1ns/1ps
module tb_t0;
    logic [3:0] p, q;

    always @*   p = 4'd9;
    always_comb q = 4'd9;

    initial begin
        #10 $display("  always @*    p=%b", p);
        $display("  always_comb  q=%b", q);
        $finish;
    end
endmodule
