// 练习 skew 的测试台：N = 4 和 N = 8 各接一份，每个周期送一组随机的字节，每一路都和它自己 g 个周期以前的输入比
`timescale 1ns/1ps
module tb_skew;
    logic        clk = 1'b0;
    logic [31:0] in4, out4, was4 [0:7];            // was[g]：g 个周期以前的输入
    logic [63:0] in8, out8, was8 [0:7];
    int          seed = 7;
    always #5 clk = ~clk;

    skew #(.N(4)) u4 (.clk, .in(in4), .out(out4));
    skew #(.N(8)) u8 (.clk, .in(in8), .out(out8));

    initial begin
        $dumpfile("build/ex_skew.vcd");
        $dumpvars(0, tb_skew);
        for (int t = 0; t < 200; t++) begin
            @(negedge clk);
            for (int g = 7; g > 0; g--) begin was4[g] = was4[g-1]; was8[g] = was8[g-1]; end
            in4 = $random(seed);
            in8 = {$random(seed), $random(seed)};
            was4[0] = in4;
            was8[0] = in8;
            #4;                                    // 时钟上升沿之前，组合逻辑已经稳定
            for (int g = 0; g < 8 && g <= t; g++) begin
                if (g < 4 && out4[8*g +: 8] !== was4[g][8*g +: 8])
                    $fatal(1, "FAIL  skew：N = 4，第 %0d 个周期，第 %0d 路是 %h，应当是它 %0d 个周期以前的输入 %h", t, g, out4[8*g +: 8], g, was4[g][8*g +: 8]);
                if (out8[8*g +: 8] !== was8[g][8*g +: 8])
                    $fatal(1, "FAIL  skew：N = 8，第 %0d 个周期，第 %0d 路是 %h，应当是它 %0d 个周期以前的输入 %h", t, g, out8[8*g +: 8], g, was8[g][8*g +: 8]);
            end
        end
        $display("PASS  skew");
        $finish;
    end
endmodule
