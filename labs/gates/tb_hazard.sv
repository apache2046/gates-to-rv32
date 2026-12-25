// hazard 的测试台：先仔细看一次毛刺，再把所有可能的输入变化都试一遍，数一数哪些会冒出毛刺
`timescale 1ns/1ps
module tb_hazard;
    logic    a = 1, b = 1, sel = 1;
    wire     y;
    int      flips = 0;                        // y 变了几次
    realtime fell, low = 0;                    // y 上一次变 0 的时刻，和它停在 0 的时长
    logic    was;
    int      one = 0, one_bad = 0, more = 0, more_bad = 0, wrong = 0;

    hazard dut (.a(a), .b(b), .sel(sel), .y(y));

    always @(y) flips++;
    always @(negedge y) fell = $realtime;
    always @(posedge y) low  = $realtime - fell;

    initial begin
        $dumpfile("build/hazard.vcd");
        $dumpvars(0, tb_hazard);
        #10;
        flips = 0; low = 0;
        sel = 0;                               // a = b = 1：按真值表，y 应当一直是 1
        #10 $display("a=b=1，sel 从 1 变 0：y 变了 %0d 次，中间有 %0.1f ns 是 0", flips, low);
        flips = 0; low = 0;
        sel = 1;
        #10 $display("a=b=1，sel 从 0 变 1：y 变了 %0d 次", flips);
        $dumpoff;

        // 从 8 种输入中的每一种，变到另外 7 种中的每一种，一共 56 种变化
        for (int from = 0; from < 8; from++)
            for (int to = 0; to < 8; to++)
                if (to != from) begin
                    {a, b, sel} = from[2:0];
                    #10;
                    was = y;
                    flips = 0;
                    {a, b, sel} = to[2:0];
                    #10;
                    if (y !== (sel ? b : a)) wrong++;
                    if ($countones(from ^ to) == 1) begin      // 只有一个输入变了
                        one++;
                        if (flips > (y != was)) one_bad++;     // 变的次数比该变的多，就是毛刺
                    end else begin
                        more++;
                        if (flips > (y != was)) more_bad++;
                    end
                end
        $display("只变一个输入      ：%0d 种变化里，%0d 种冒出毛刺", one, one_bad);
        $display("同时变两三个输入  ：%0d 种变化里，%0d 种冒出毛刺", more, more_bad);
        if (wrong != 0) begin
            $display("FAIL  hazard：等稳定之后，仍有 %0d 次和真值表不符", wrong);
            $fatal(1);
        end
        $display("PASS  hazard：等稳定之后，每一次都和真值表一致");
        $finish;
    end
endmodule
