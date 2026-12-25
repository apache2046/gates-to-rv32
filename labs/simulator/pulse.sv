// 同一个输入，两种延迟。y1 是连续赋值的延迟，y2 是非阻塞赋值右边的延迟，都是 3 ns
`timescale 1ns/1ns
module tb_pulse;
    logic a = 1'b0, y2 = 1'b0;
    wire  y1;

    assign #3 y1 = a;                 // 惯性延迟：比 3 ns 窄的脉冲过不去
    always @(a) y2 <= #3 a;           // 传输延迟：来什么就推迟 3 ns 送什么

    initial begin
        $dumpfile("build/pulse.vcd");
        $dumpvars(0, tb_pulse);
        #10 a = 1'b1;
        #2  a = 1'b0;                 // 2 ns 宽
        #8  a = 1'b1;
        #5  a = 1'b0;                 // 5 ns 宽
        #10 $finish(0);
    end
endmodule
