// path 的测试台：把时钟周期一点一点调短，看右边的触发器从什么时候开始采错
`timescale 1ns/1ps
module tb_path;
    localparam logic [0:15] BITS = 16'b0110_1000_1110_0101;     // 依次送进去的 16 位
    logic clk = 0, d = 0;
    wire  q1, q2;
    int   wrong, tries, flips;
    real  shortest = 0;
    logic ok = 1;

    path dut (.clk(clk), .d(d), .q1(q1), .q2(q2));

    always @(q2) flips++;

    // 用周期 T 跑 16 个周期。clk 为 1 的时间固定 5 ns，只把后面为 0 的那一段变短；
    // d 在沿之后 1 ns 换成下一位，离前后两个沿都够远
    task automatic run(input real T);
        wrong = 0; tries = 0;
        clk = 0; d = BITS[0];
        #50;
        for (int i = 0; i < 16; i++) begin
            clk = 1; flips = 0;                 // 这个沿：左边采到 BITS[i]，右边应当采到 BITS[i-1]
            #1 if (i < 15) d = BITS[i + 1];
            #4 clk = 0;
            #(T - 5.0);                         // 等到下一个沿之前再看
            if (i > 0) begin
                tries++;
                // 值不对算错；来回翻也算错，哪怕最后碰巧停在对的值上
                if (q2 !== BITS[i - 1] || flips > 1) wrong++;
            end
        end
    endtask

    initial begin
        $dumpfile("build/path.vcd");
        $dumpvars(0, tb_path);
        for (real T = 15.0; T > 10.9; T -= 0.5) begin
            run(T);
            if (wrong == 0) $display("周期 %4.1f ns：全对", T);
            else            $display("周期 %4.1f ns：%0d 次里错了 %0d 次", T, tries, wrong);
            if (wrong != 0) ok = 0;
            if (ok) shortest = T;
        end
        if (shortest == 0) begin
            $display("FAIL  path：周期 15 ns 就已经不对了");
            $fatal(1);
        end
        $display("PASS  path：周期不短于 %0.1f ns 都没有问题", shortest);
        $finish;
    end
endmodule
