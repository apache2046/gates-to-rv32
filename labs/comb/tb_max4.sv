// max4 的测试台：让最大值轮流出现在四个位置，再加随机数
`timescale 1ns/1ps
module tb_max4;
    logic [7:0] a, b, c, d, y, want;

    max4 dut (.a(a), .b(b), .c(c), .d(d), .y(y));

    task automatic check(input logic [31:0] v);
        {a, b, c, d} = v;
        #1;
        want = a;
        if (b > want) want = b;
        if (c > want) want = c;
        if (d > want) want = d;
        if (y !== want) begin
            $display("FAIL  max4：a=%0d b=%0d c=%0d d=%0d 时 y=%0d，应当是 %0d", a, b, c, d, y, want);
            $fatal(1);
        end
    endtask

    initial begin
        check(32'hC8_01_02_03);
        check(32'h01_C8_02_03);
        check(32'h01_02_C8_03);
        check(32'h01_02_03_C8);
        repeat (2000) check($urandom);
        $display("PASS  max4：2004 组全部正确");
        $finish;
    end
endmodule
