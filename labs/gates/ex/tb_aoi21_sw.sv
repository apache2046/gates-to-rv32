// aoi21_sw 的测试台：8 种输入全部试一遍，z 和 x 各说明一种接线错误
`timescale 1ns/1ps
module tb_aoi21_sw;
    logic a, b, c, want;
    wire  y;
    int   bad = 0;

    aoi21_sw dut (.a(a), .b(b), .c(c), .y(y));

    initial begin
        for (int i = 0; i < 8; i++) begin
            {a, b, c} = i[2:0];
            want = ~((a & b) | c);
            #10;
            if (y !== want) begin
                if      (y === 1'bz) $display("  a=%b b=%b c=%b：y=z，上下两半都没有通，应当是 %b", a, b, c, want);
                else if (y === 1'bx) $display("  a=%b b=%b c=%b：y=x，上下两半同时通了，应当是 %b", a, b, c, want);
                else                 $display("  a=%b b=%b c=%b：y=%b，应当是 %b", a, b, c, y, want);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  aoi21_sw：8 种输入里有 %0d 种不对", bad);
            $fatal(1);
        end
        $display("PASS  aoi21_sw：8 种输入全部正确，没有短路，也没有悬空");
        $finish;
    end
endmodule
