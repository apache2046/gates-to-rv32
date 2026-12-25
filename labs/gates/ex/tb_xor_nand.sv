// xor_nand 的测试台：4 种输入全部试一遍
`timescale 1ns/1ps
module tb_xor_nand;
    logic a, b;
    wire  y;
    int   bad = 0;

    xor_nand dut (.a(a), .b(b), .y(y));

    initial begin
        for (int i = 0; i < 4; i++) begin
            {a, b} = i[1:0];
            #10;
            if (y !== (a != b)) begin
                $display("  a=%b b=%b：y=%b，应当是 %b", a, b, y, a != b);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  xor_nand：4 种输入里有 %0d 种不对", bad);
            $fatal(1);
        end
        $display("PASS  xor_nand：只用与非门，搭出了异或");
        $finish;
    end
endmodule
