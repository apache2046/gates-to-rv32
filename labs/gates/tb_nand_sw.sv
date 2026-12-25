// nand_sw 的测试台：4 种输入全部试一遍，和 ~(a & b) 比较
`timescale 1ns/1ps
module tb_nand_sw;
    logic a, b;
    wire  y;
    int   bad = 0;

    nand_sw dut (.a(a), .b(b), .y(y));

    initial begin
        $dumpfile("build/nand_sw.vcd");
        $dumpvars(0, tb_nand_sw);
        $display(" a b | y | ~(a & b)");
        for (int i = 0; i < 4; i++) begin
            {a, b} = i[1:0];               // i 从 0 数到 3，它的两位就是 a、b 的 4 种组合
            #10;
            $display(" %b %b | %b |    %b", a, b, y, ~(a & b));
            if (y !== ~(a & b)) bad++;
        end
        if (bad != 0) begin
            $display("FAIL  nand_sw：4 种输入里有 %0d 种不对", bad);
            $fatal(1);
        end
        $display("PASS  nand_sw：4 种输入都和 ~(a & b) 一致");
        $finish;
    end
endmodule
