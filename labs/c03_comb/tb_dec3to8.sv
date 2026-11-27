`timescale 1ns/1ps
module tb_dec3to8;
    logic       en;
    logic [2:0] sel;
    logic [7:0] y;

    dec3to8 dut (.*);

    initial begin
        $dumpfile("build/dec3to8.vcd");
        $dumpvars(0, tb_dec3to8);
        en = 1'b1;
        for (int i = 0; i < 8; i++) begin
            sel = i[2:0]; #10;
            $display("sel=%0d  y=%b", sel, y);
            if (y !== (8'd1 << i)) $fatal(1, "译码错误");
            if ($countones(y) != 1) $fatal(1, "不是独热码");
        end
        en = 1'b0; #10;
        if (y !== 8'd0) $fatal(1, "en=0 时输出应为全 0");
        $display("PASS  dec3to8");
        $finish;
    end
endmodule
