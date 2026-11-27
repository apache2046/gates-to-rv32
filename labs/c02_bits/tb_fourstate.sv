// 观察 x 和 z：输入从“没人赋值”开始，一个一个变成确定值
`timescale 1ns/1ps
module tb_fourstate;
    logic a, b, s, en;            // 声明后没有赋值：初值是 x
    logic y_and, y_or, y_xor, y_mux;
    wire  y_tri;

    fourstate dut (.*);           // .* ：端口名和信号名相同就自动连上

    // 期望值用 === 比较：它把 x、z 也当成普通的值逐位对比
    task automatic expect4(input string what, input logic got, input logic want);
        if (got !== want) $fatal(1, "%s = %b，期望 %b（%0t）", what, got, want, $time);
    endtask

    initial begin
        $dumpfile("build/fourstate.vcd");
        $dumpvars(0, tb_fourstate);
        en = 1'b0;
        #10;                                  // 0–10 ns：a、b、s 都是 x
        expect4("x & x", y_and, 1'bx);
        expect4("三态门关闭", y_tri, 1'bz);

        a = 1'b0; #10;                        // 10–20 ns：a=0，b 仍是 x
        expect4("0 & x", y_and, 1'b0);        // 与门：有一个 0 就够了
        expect4("0 | x", y_or,  1'bx);        // 或门：还得看 b
        expect4("0 ^ x", y_xor, 1'bx);

        a = 1'b1; #10;                        // 20–30 ns：a=1，b 仍是 x
        expect4("1 & x", y_and, 1'bx);
        expect4("1 | x", y_or,  1'b1);        // 或门：有一个 1 就够了

        b = 1'b1; #10;                        // 30–40 ns：a=1 b=1，s 仍是 x
        expect4("s=x 且两路相同", y_mux, 1'b1);  // 选哪路都是 1，所以结果确定
        b = 1'b0; #10;                        // 40–50 ns：a=1 b=0，s 仍是 x
        expect4("s=x 且两路不同", y_mux, 1'bx);

        s = 1'b1; en = 1'b1; #10;             // 50–60 ns：全部确定，三态门打开
        expect4("s=1 选 a", y_mux, 1'b1);
        expect4("三态门打开", y_tri, 1'b1);
        en = 1'b0; #10;                       // 60–70 ns：三态门再次关闭
        expect4("三态门关闭", y_tri, 1'bz);

        // == 遇到 x 给不出答案；=== 可以
        $display("1'bx ==  1'b1 的结果是 %b", 1'bx ==  1'b1);
        $display("1'bx === 1'b1 的结果是 %b", 1'bx === 1'b1);
        $display("1'bx === 1'bx 的结果是 %b", 1'bx === 1'bx);
        $display("PASS  fourstate");
        $finish;
    end
endmodule
