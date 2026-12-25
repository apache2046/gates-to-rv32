// 练习 dffn_clr 的测试台：先看它在哪个沿换值，再在下降沿附近扫描，最后试清零
`timescale 1ns/1ps
module tb_dffn_clr;
    logic    d = 0, clk = 1, clr = 0;
    wire     q, qn;
    int      flips = 0, bad = 0;
    realtime q_at = 0, fell;

    dffn_clr dut (.d(d), .clk(clk), .clr(clr), .q(q), .qn(qn));

    always @(q) begin
        flips++;
        q_at = $realtime;
    end

    task automatic check(input logic want, input string what);
        if (q !== want || qn !== ~want) begin
            $display("  错：%s，q=%b qn=%b，应当是 q=%b qn=%b", what, q, qn, want, ~want);
            bad++;
        end
    endtask

    // 一个完整的周期，把 v 存进去。d 离两个沿都很远
    task automatic load(input logic v);
        clk = 1; #15 d = v; #15 clk = 0; #15;
    endtask

    // d 在下降沿前后的 off 处变化，返回采到了什么
    task automatic scan(input logic old, input real off, output string got);
        load(old);
        clk = 1; flips = 0;
        fork
            #(20.0 + off) d = ~old;
            #20 clk = 0;
        join
        #25;
        got = (q === ~old && flips == 1) ? "新值" : (q === old && flips == 0) ? "旧值" : "出错";
    endtask

    string v01, v10;
    real   setup = -1, hold = -1;
    logic  clean = 1;
    initial begin
        $dumpfile("build/ex_dffn_clr.vcd");
        $dumpvars(0, tb_dffn_clr);

        // 一、换值的是哪个沿
        load(1'b0); load(1'b1);
        check(1'b1, "下降沿之后，应当采到 d = 1");
        #10 d = 0; #10 clk = 1; #15;
        check(1'b1, "上升沿之后，q 不应当动");
        #5  clk = 0; fell = $realtime; #15;
        check(1'b0, "下降沿之后，应当采到 d = 0");
        if (bad == 0) $display("  在下降沿换值，时钟到输出 %0.1f ns", q_at - fell);

        // 二、在下降沿附近扫描
        if (bad == 0) begin
            for (real off = -6.0; off < 3.1; off += 0.5) begin
                scan(1'b0, off, v01);
                scan(1'b1, off, v10);
                if (clean && v01 == "新值" && v10 == "新值") setup = -off;
                else clean = 0;
                if (v01 == "旧值" && v10 == "旧值") begin
                    if (hold < 0) hold = off;
                end else hold = -1;
            end
            $display("  建立时间 %0.1f ns，保持时间 %0.1f ns", setup, hold);
            if (setup <= 0 || hold < 0) begin
                $display("  错：离下降沿很远的地方也没有采对");
                bad++;
            end
        end

        // 三、清零：clk 停在 0 和 1 各试一次，松开之后也不许变回去
        for (int level = 0; level < 2; level++) begin
            load(1'b1);
            clk = 1; #15;
            if (level == 0) begin clk = 0; #15; end
            clr = 1; #15 check(1'b0, $sformatf("clk 停在 %0d、d = 1 时按下 clr", level));
            clr = 0; #15 check(1'b0, $sformatf("clk 停在 %0d 时松开 clr，应当保持 0", level));
            d = 0; #5;
        end
        // 按住 clr 的时候来一个下降沿，既不许存进 1，也不许冒一下
        load(1'b1);
        clk = 1; #15 clr = 1; #10 flips = 0;
        clk = 0; #10 check(1'b0, "按住 clr 时来了一个下降沿");
        if (flips != 0) begin
            $display("  错：按住 clr 时来了一个下降沿，q 冒出去又回来，翻了 %0d 次", flips);
            bad++;
        end
        clr = 0; #15 check(1'b0, "然后松开 clr，应当保持 0");
        load(1'b1);
        check(1'b1, "清零之后还能正常存 1");

        if (bad != 0) begin
            $display("FAIL  dffn_clr：%0d 处不对", bad);
            $fatal(1);
        end
        $display("PASS  dffn_clr：下降沿触发，随时可以清零");
        $finish;
    end
endmodule
