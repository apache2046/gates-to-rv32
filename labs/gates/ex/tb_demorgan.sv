// demorgan 的测试台：改写前后，8 种输入下的输出必须一样
`timescale 1ns/1ps
module tb_demorgan;
    logic       a, b, c, y1, y2, y3;
    logic [2:0] got, want;
    int         bad = 0;

    demorgan dut (.a(a), .b(b), .c(c), .y1(y1), .y2(y2), .y3(y3));

    initial begin
        for (int i = 0; i < 8; i++) begin
            {a, b, c} = i[2:0];
            #10;
            got  = {y1, y2, y3};
            want = {~(a & b & c), ~(a | ~b), ~((a & b) | c)};
            if (got !== want) begin
                $display("  a=%b b=%b c=%b：y1 y2 y3 = %b %b %b，应当是 %b %b %b",
                         a, b, c, y1, y2, y3, want[2], want[1], want[0]);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  demorgan：8 种输入里有 %0d 种和原来的式子不一样", bad);
            $fatal(1);
        end
        $display("PASS  demorgan：三个式子都和原来的等价，取反全部推到了输入上");
        $finish;
    end
endmodule
