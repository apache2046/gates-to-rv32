// 整数除法和取余往哪边取整；$clog2 和 $bits
`timescale 1ns/1ps
module tb_divmod;
    int          p, q;
    logic [11:0] imm;

    task automatic show(input int x, input int d);
        p = x; q = d;
        #1 $display("%3d / %2d = %2d    %3d %% %2d = %2d", p, q, p / q, p, q, p % q);
    endtask

    initial begin
        show( 7,  2);
        show(-7,  2);
        show( 7, -2);
        show(-7, -2);
        $display("-7 >>> 1 = %0d", -7 >>> 1);
        $display("$clog2(8) = %0d，$clog2(9) = %0d，$clog2(16) = %0d", $clog2(8), $clog2(9), $clog2(16));
        $display("$bits(imm) = %0d", $bits(imm));
        $finish;
    end
endmodule
