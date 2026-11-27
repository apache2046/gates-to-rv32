`timescale 1ns/1ps
module tb_mux4;
    logic [7:0] d0, d1, d2, d3, y;
    logic [1:0] sel;

    mux4 dut (.*);

    initial begin
        $dumpfile("build/mux4.vcd");
        $dumpvars(0, tb_mux4);
        d0 = 8'h10; d1 = 8'h21; d2 = 8'h32; d3 = 8'h43;
        for (int i = 0; i < 4; i++) begin
            sel = i[1:0]; #10;
            if (y !== {i[3:0], i[3:0]} + 8'h10) $fatal(1, "sel=%0d y=%h", sel, y);
        end
        // 数据在变、sel 不变时，输出要立刻跟着被选中的那一路
        sel = 2'd2; d2 = 8'hAB; #10;
        if (y !== 8'hAB) $fatal(1, "y 没有跟随 d2");
        d0 = 8'hEE; #10;
        if (y !== 8'hAB) $fatal(1, "没被选中的 d0 影响了输出");
        $display("PASS  mux4");
        $finish;
    end
endmodule
