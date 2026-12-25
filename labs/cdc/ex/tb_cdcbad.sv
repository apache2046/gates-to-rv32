// cdcbad 的测试台：每次都打开亚稳态模型跑。四处分别检查，哪一处不对说哪一处。
// ① 的错仿真看不出来（计数器的触发器没有带模型），由 make 随后跑的结构检查来看
`timescale 1ns/1ps
module tb_cdcbad;
    logic       clk_a = 1'b0, clk_b = 1'b0, rst_a = 1'b1, rst_b = 1'b1;
    logic       a_flag = 1'b0, a_x = 1'b1, a_y = 1'b0, a_req = 1'b0;
    logic [3:0] a_level = 4'd0, level_b;
    logic [7:0] cnt_b;
    logic       both_b, start_b, busy_b;

    cdcbad dut (.*);

    always #5.0  clk_a = ~clk_a;
    always #3.65 clk_b = ~clk_b;

    logic [3:0] prev = 4'd0;
    bit         on   = 1'b0;
    int         bad2 = 0, bad3 = 0, bad4 = 0, bad1 = 0, lost = 0;
    always @(posedge clk_b) begin
        #0.5;
        if (on) begin
            if (both_b)                                 bad2++;     // x、y 从来没有同时为 1 过
            if (start_b !== busy_b)                     bad3++;
            if (level_b !== a_level && level_b !== prev) bad4++;
        end
    end

    // x 和 y 总是在同一个沿上交接
    int cyc = 0;
    always @(negedge clk_a) begin
        cyc++;
        if (cyc % 3 == 0) begin
            a_x = ~a_x;
            a_y = ~a_y;
        end
    end

    logic [7:0] cnt_0, grew;
    initial begin
        cdc_sim::init();
        repeat (6) @(negedge clk_a);
        rst_a = 1'b0;
        repeat (6) @(negedge clk_b);
        rst_b = 1'b0;
        repeat (30) @(posedge clk_b);
        on = 1'b1;
        for (int i = 0; i < 400; i++) begin
            repeat (20 + cdc_sim::rnd() % 8) @(negedge clk_a);
            prev    = a_level;
            a_level = 4'(cdc_sim::rnd());
            a_req   = ~a_req;
            if (i % 10 == 9) begin                              // flag 高 40 个 clk_b 周期左右，计数应当增加差不多这么多
                cnt_0  = cnt_b;
                a_flag = 1'b1;
                repeat (40) @(posedge clk_b);
                @(negedge clk_a) a_flag = 1'b0;
                repeat (8) @(posedge clk_b);
                #0.5;
                grew = cnt_b - cnt_0;
                if (grew < 8'd36 || grew > 8'd44) bad1++;
            end
        end
        if (level_b !== a_level) begin
            repeat (20) @(posedge clk_b);
            if (level_b !== a_level) bad4++;
        end
        // 前面 a_level 总和 a_req 一起变。它们没有关系：现在只变 a_level，level_b 也要在下一次改变之前跟上
        for (int i = 0; i < 60; i++) begin
            prev    = a_level;
            a_level = a_level + 4'd1 + 4'(cdc_sim::rnd() % 15);
            repeat (20 + cdc_sim::rnd() % 8) @(negedge clk_a);
            if (level_b !== a_level) lost++;
        end
        if (bad1 != 0) $display("  ① cnt_b 数出来的周期数不对，%0d 次", bad1);
        if (bad2 != 0) $display("  ② x 和 y 从来没有同时为 1，both_b 却高了 %0d 个周期", bad2);
        if (bad3 != 0) $display("  ③ start_b 和 busy_b 有 %0d 个周期不一样", bad3);
        if (bad4 != 0) $display("  ④ level_b 有 %0d 个周期是从来没有过的值（或者最后没有跟上）", bad4);
        if (lost != 0) $display("  ④ a_level 变了而 a_req 没有动，level_b 就没有跟上，%0d 次", lost);
        if (bad1 + bad2 + bad3 + bad4 + lost != 0) begin
            $display("FAIL  cdcbad：仿真里还有错");
            $fatal(1, "跨时钟域出错");
        end
        $display("PASS  cdcbad：打开亚稳态模型的仿真通过");
        $finish;
    end
endmodule
