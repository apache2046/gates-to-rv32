// dec3to8 的测试台：16 种输入全部试一遍，再单独检查“是不是恰好一位为 1”
`timescale 1ns/1ps
module tb_dec3to8;
    logic       en;
    logic [2:0] sel;
    logic [7:0] y;

    dec3to8 dut (.en(en), .sel(sel), .y(y));

    initial begin
        $dumpfile("build/dec3to8.vcd");
        $dumpvars(0, tb_dec3to8);
        for (int i = 0; i < 16; i++) begin
            {en, sel} = {~i[3], i[2:0]};    // 先试 en = 1 的 8 种
            #10;
            if (en) $display("  sel=%0d   y=%b", sel, y);
            if (y !== (en ? 8'd1 << sel : 8'd0) || $countones(y) != int'(en)) begin
                $display("FAIL  dec3to8：en=%b sel=%0d 时 y=%b", en, sel, y);
                $fatal(1);
            end
        end
        $display("PASS  dec3to8：16 种输入全部正确");
        $finish;
    end
endmodule
