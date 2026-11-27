// 练习 1.1 的测试台：三人表决器，至少两个输入为 1 时输出 1。
`timescale 1ns/1ps
module tb_maj3;
    logic a, b, c, y;
    int   errors = 0;

    maj3 dut (.a(a), .b(b), .c(c), .y(y));

    initial begin
        $dumpfile("build/maj3.vcd");
        $dumpvars(0, tb_maj3);
        for (int i = 0; i < 8; i++) begin
            {a, b, c} = i[2:0];
            #10;
            // 期望值用“数一数有几个 1”来算，和被测电路的写法无关
            if (y !== ((a + b + c) >= 2)) begin
                $display("FAIL  a=%b b=%b c=%b  y=%b", a, b, c, y);
                errors++;
            end
        end
        if (errors != 0) $fatal(1, "maj3：%0d 行与真值表不符", errors);
        $display("PASS  maj3：真值表 8 行全部符合");
        $finish;
    end
endmodule
