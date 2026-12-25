// 环形振荡器：一个与非门、两个反相器首尾相接，en 为 1 时自己振荡
`timescale 1ns/1ns
module tb_ring;
    logic en;
    wire  a, b, c;

    assign #1 a = ~(en & c);
    assign #1 b = ~a;
    assign #1 c = ~b;

    initial begin
        $dumpfile("build/ring.vcd");
        $dumpvars(0, tb_ring);
        en = 1'b0;
        #10 en = 1'b1;
        #20 $finish(0);
    end
endmodule
