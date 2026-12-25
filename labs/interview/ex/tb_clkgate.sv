// clkgate 的测试台：en 在时钟为高、为低的时候都乱跳，盯住 gclk 的每一个沿。
// 每个上升沿到来时看一眼 en：那一眼决定这个周期应不应该有脉冲
`timescale 1ns/1ps
module tb_clkgate;
    logic    clk = 1'b0, en = 1'b0, gclk;
    int      errors = 0, pulses = 0, cycles = 0;
    logic    want = 1'b0;                // 这个周期应当有脉冲
    bit      rose = 1'b0;                // 这个周期里 gclk 上升过
    realtime t_clk = 0;                  // clk 最近一次变化的时刻

    clkgate dut (.*);

    always #5 clk = ~clk;

    task automatic bad(input string why);
        if (errors < 4) $display("  %0.3f ns：%s", $realtime, why);
        errors++;
    endtask

    // en 的变化时刻都不在时钟沿上：每半个周期里随机跳 0 到 3 次
    initial forever begin
        #0.3;
        repeat ($urandom_range(3)) begin
            #($urandom_range(1000, 100) / 1000.0);
            en = 1'($urandom);
        end
        @(clk);
    end

    always @(clk) t_clk = $realtime;
    always @(posedge clk) begin
        want = en;
        cycles++;
        #0.001 if (want && gclk !== 1'b1)      bad("上升沿之前 en = 1，这个周期的 gclk 应当有一个脉冲");
               else if (!want && gclk !== 1'b0) bad("上升沿之前 en = 0，这个周期的 gclk 应当一直是低");
               else if (rose && !want)          bad("这个周期不该有脉冲，gclk 却在上升沿上闪了一下又落下去：真实电路里就是一截毛刺");
        #4.9   if (gclk !== want) bad("clk 还是高的，gclk 已经变了：脉冲被切断，或者半路上冒出来一截");
    end
    always @(negedge clk) #0.001 begin
        if (gclk !== 1'b0) bad("clk 是低的，gclk 却是 1");
        rose = 1'b0;
    end

    // gclk 的沿必须和 clk 的沿在一起，否则就是半截的脉冲
    always @(posedge gclk) begin
        pulses++;
        rose = 1'b1;
        if ($realtime != t_clk) bad("gclk 在 clk 已经变高之后才上升");
    end
    always @(negedge gclk) if ($realtime != t_clk) bad("gclk 在 clk 还没有变低的时候就下降了");

    initial begin
        $dumpfile("build/clkgate.vcd");
        $dumpvars(0, tb_clkgate);
        #40000;
        if (errors != 0) begin
            $display("FAIL  clkgate：%0d 处不对", errors);
            $fatal(1);
        end
        $display("PASS  clkgate：%0d 个周期里放过去 %0d 个完整的脉冲，没有一个半截的", cycles, pulses);
        $finish;
    end
endmodule
