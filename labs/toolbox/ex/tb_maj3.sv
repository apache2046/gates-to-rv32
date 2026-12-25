// maj3 的测试台：8 种输入全部试一遍，把每一处不符都报出来
`timescale 1ns/1ps
module tb_maj3;
    logic a, b, c, y;
    int   bad = 0;

    maj3 dut (.a(a), .b(b), .c(c), .y(y));

    initial begin
        for (int i = 0; i < 8; i++) begin
            {a, b, c} = i[2:0];
            #10;
            if (y !== (a + b + c >= 2)) begin
                $display("  a=%b b=%b c=%b：y=%b，应当是 %b", a, b, c, y, (a + b + c >= 2));
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  maj3：8 种输入里有 %0d 种不对", bad);
            $fatal(1);
        end
        $display("PASS  maj3：8 种输入全部正确");
        $finish;
    end
endmodule
