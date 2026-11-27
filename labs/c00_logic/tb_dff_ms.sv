// 建立时间和保持时间是量出来的：让 d 在时钟沿前后不同的时刻变化，看触发器采到了什么。
`timescale 1ns/1ps
module tb_dff_ms;
    logic d = 0, clk = 0;
    wire  q, qn;
    int   toggles = 0;

    dff_ms dut (.*);

    always @(q) toggles++;

    // 一次试验占 200 ns：
    //   先把 old 存进触发器；然后在 110 ns 处给一个时钟上升沿，
    //   让 d 在“110 ns + off”这个时刻从 old 变成相反的值（off 为负，就是在沿之前变）。
    //   沿之后看 q：稳稳地是新值、稳稳地是旧值，还是别的情况。
    task automatic trial(input logic old, input real off, output string verdict);
        realtime t0;
        t0 = $realtime;
        clk = 0; d = old;
        #30 clk = 1;
        #30 clk = 0;
        #30 toggles = 0;                                // 90 ns：触发器里现在是 old
        fork
            #(20.0 + off) d = ~old;
            #20.0         clk = 1;                      // 110 ns：要观察的那个上升沿
        join
        #(160.0 - ($realtime - t0));
        if      (q === ~old && toggles == 1) verdict = "新值";
        else if (q === old  && toggles == 0) verdict = "旧值";
        else                                 verdict = "出错";
        clk = 0;
        #(200.0 - ($realtime - t0));
    endtask

    string v01, v10, side;
    real   last_new = -99.0, first_old = 99.0;
    logic  seen_bad = 0;

    initial begin
        if ($test$plusargs("vcd")) begin
            $dumpfile("build/dff_ms.vcd");
            $dumpvars(0, tb_dff_ms);
        end
        $display("d 变化的时刻     0 → 1    1 → 0");
        for (real off = -6.0; off <= 3.01; off += 0.5) begin
            trial(1'b0, off, v01);
            trial(1'b1, off, v10);
            if (off < 0) side = "沿之前"; else if (off > 0) side = "沿之后"; else side = "正在沿上";
            $display("%s %3.1f ns     %s     %s", side, off < 0 ? -off : off, v01, v10);
            if (v01 == "新值" && v10 == "新值" && !seen_bad) last_new = off;
            else seen_bad = 1;
            if (v01 == "旧值" && v10 == "旧值") begin
                if (first_old > 98.0) first_old = off;
            end else first_old = 99.0;
        end
        if (last_new < -98.0 || first_old > 98.0) $fatal(1, "dff_ms：离沿很远的地方也没采对");
        $display("PASS  dff_ms：d 在沿之前 %0.1f ns 或更早变，采到新值；在沿之后 %0.1f ns 或更晚变，留着旧值；中间这一段不能动", -last_new, first_old);
        $finish;
    end
endmodule
