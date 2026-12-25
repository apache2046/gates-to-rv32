// 量一只触发器的三个时间：让 d 在时钟沿前后不同的时刻变化，看 q 采到了什么
`timescale 1ns/1ps
module tb_dff_ms #(parameter D = 1);            // D：触发器里每个门的延迟（ns）
    logic    d = 0, clk = 0;
    wire     q, qn;
    int      flips = 0;                         // 沿之后 q 翻了几次
    realtime edge_at, q_at;                     // 时钟沿的时刻，q 最后一次变化的时刻
    string   v01, v10, when_;
    real     setup = -1, hold = -1, tcq01, tcq10;
    logic    clean = 1;

    dff_ms #(.D(D)) dut (.d(d), .clk(clk), .q(q), .qn(qn));

    always @(q) begin
        flips++;
        q_at = $realtime;
    end

    // 一次试验 200 ns：先把 old 存进触发器，再在第 110 ns 给一个上升沿；
    // d 在“沿 + off”这个时刻变成相反的值（off 是负数，就是在沿之前变）。最后看 q 停在哪里
    task automatic trial(input logic old, input real off, output string verdict);
        realtime t0;
        t0 = $realtime;
        clk = 0; d = old;
        #30 clk = 1;
        #30 clk = 0;
        #30 flips = 0;
        fork
            #(20.0 + off) d = ~old;
            #20.0 begin clk = 1; edge_at = $realtime; end
        join
        #(170.0 - ($realtime - t0));
        if      (qn !== ~q)                verdict = "出错";      // qn 永远和 q 相反
        else if (q === ~old && flips == 1) verdict = "新值";
        else if (q === old  && flips == 0) verdict = "旧值";
        else                               verdict = "出错";
        clk = 0;
        #(200.0 - ($realtime - t0));
    endtask

    initial begin
        if ($test$plusargs("one")) begin        // 只做一次试验，把波形记下来慢慢看
            $dumpfile("build/dff_ms.vcd");
            $dumpvars(0, tb_dff_ms);
            trial(1'b1, -1.0 * D, v10);
            $display("d 在沿之前 %0.1f ns 从 1 变 0：%s，60 ns 里 q 翻了 %0d 次", 1.0 * D, v10, flips);
        end else if ($test$plusargs("late")) begin      // d 离沿越近，输出出来得越晚
            $display("d 从 1 变 0 的时刻    时钟到输出");
            for (real off = -6.0 * D; off < -1.4 * D; off += 0.5 * D) begin
                trial(1'b1, off, v10);
                $display("  沿之前 %3.1f ns         %3.1f ns", -off, q_at - edge_at);
            end
        end else begin
            trial(1'b0, -20.0, v01); tcq01 = q_at - edge_at;       // d 早早就稳定了：量时钟到输出
            trial(1'b1, -20.0, v10); tcq10 = q_at - edge_at;
            $display("d 变化的时刻     0 变 1    1 变 0");
            for (real off = -3.0 * D; off < 1.5 * D + 0.01; off += 0.5) begin
                trial(1'b0, off, v01);
                trial(1'b1, off, v10);
                if      (off < -0.01) when_ = $sformatf("沿之前 %3.1f ns", -off);
                else if (off >  0.01) when_ = $sformatf("沿之后 %3.1f ns",  off);
                else                  when_ = "正好在沿上   ";
                $display("%s     %s      %s", when_, v01, v10);
                // 建立时间：从最早的开始，一直都采到新值，最晚能晚到哪一次
                if (clean && v01 == "新值" && v10 == "新值") setup = -off;
                else clean = 0;
                // 保持时间：从哪一次开始，后面一直都留着旧值
                if (v01 == "旧值" && v10 == "旧值") begin
                    if (hold < 0) hold = off;
                end else hold = -1;
            end
            $display("每个门 %0d ns：建立时间 %0.1f ns，保持时间 %0.1f ns，时钟到输出 %0.1f ns（0 变 1）、%0.1f ns（1 变 0）",
                     D, setup, hold, tcq01, tcq10);
            if (setup < 0 || hold < 0) begin
                $display("FAIL  dff_ms：离时钟沿很远的地方也没有采对，这不是一只触发器");
                $fatal(1);
            end
            $display("PASS  dff_ms：沿之前早早变，采到新值；沿之后很晚变，留着旧值；中间有一段不能动");
        end
        $finish;
    end
endmodule
