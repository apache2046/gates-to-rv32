// 【先别看】12 个错误版本各一段最短的激励，证明它真的违反规格书。应当的值是照着规格书手算的，
// 正确的设计必须和手算的一样，错误的版本必须不一样；两个条件有一个不满足就报 FAIL。
//   +no=7    看哪一个版本。good 是正确的设计，bad 是那个错误版本，吃的是同样的输入
`timescale 1ns/1ps
module tb_trace;
    logic        clk = 1'b0, rst = 1'b0, we = 1'b0, cap = 1'b0;
    logic [2:0]  addr = 3'd7;
    logic [15:0] wdata = 16'd0, g_rdata, b_rdata;
    logic        g_pwm, g_irq, b_pwm, b_irq;

    ptimer_good good (.clk(clk), .rst(rst), .we(we), .addr(addr), .wdata(wdata), .rdata(g_rdata), .cap(cap), .pwm(g_pwm), .irq(g_irq));
    ptimer_bad  bad  (.clk(clk), .rst(rst), .we(we), .addr(addr), .wdata(wdata), .rdata(b_rdata), .cap(cap), .pwm(b_pwm), .irq(b_irq));
    always #5 clk = ~clk;

    localparam logic [2:0] CTRL = 3'd0, PRESC = 3'd1, PERIOD = 3'd2, CMP = 3'd3, COUNT = 3'd4, CAPT = 3'd5, FLAG = 3'd6, NONE = 3'd7;

    int no = 1, edges = 0;

    function automatic string name(input logic [2:0] a);
        case (a)
            CTRL: name = "CTRL"; PRESC: name = "PRESC"; PERIOD: name = "PERIOD"; CMP: name = "CMP";
            COUNT: name = "COUNT"; CAPT: name = "CAPT"; FLAG: name = "FLAG"; default: name = "7 号地址";
        endcase
    endfunction

    // 一次调用 = 一个时钟沿。w：这一拍写不写；c：cap 的值
    task automatic step(input logic w, input logic [2:0] a, input logic [15:0] d, input logic c, input bit say = 1'b1);
        we = w; addr = a; wdata = d; cap = c;
        edges++;
        if (say) begin
            if (rst)         $display("  第 %0d 个沿  复位", edges);
            else if (w && c) $display("  第 %0d 个沿  写 %s = %h，同时 cap = 1", edges, name(a), d);
            else if (w)      $display("  第 %0d 个沿  写 %s = %h", edges, name(a), d);
            else if (c)      $display("  第 %0d 个沿  cap = 1", edges);
            else             $display("  第 %0d 个沿  什么也不做", edges);
        end
        @(negedge clk);
        we = 1'b0; addr = NONE; wdata = 16'd0; cap = 1'b0;
    endtask

    task automatic verdict(input string item, input string what, input logic [15:0] want, input logic [15:0] g, input logic [15:0] b);
        $display("  这时 %s 应当是 %h。正确的设计：%h；%02d 号：%h", what, want, g, no, b);
        if (g !== want)      begin $display("FAIL  trace：正确的设计和手算的不一样"); $fatal(1); end
        else if (b === want) begin $display("FAIL  trace：%02d 号没有露馅", no); $fatal(1); end
        else                 $display("PASS  trace：%02d 号违反 %s，用了 %0d 个时钟沿", no, item, edges);
    endtask

    task automatic reg_is(input string item, input logic [2:0] a, input logic [15:0] want);
        addr = a;
        #1;
        verdict(item, name(a), want, g_rdata, b_rdata);
    endtask

    initial begin
        if ($value$plusargs("no=%d", no)) ;
        $dumpfile($sformatf("build/trace_%02d.vcd", no));
        $dumpvars(0, tb_trace);
        rst = 1'b1; step(0, NONE, 0, 0); rst = 1'b0;
        case (no)
            1: begin                                // 只开 LOST 的中断，弄出 LOST
                step(1, CTRL, 16'h0040, 1); step(0, NONE, 0, 0); step(0, NONE, 0, 1);
                verdict("S16", "irq", 16'd1, {15'd0, g_irq}, {15'd0, b_irq});
            end
            2: begin                                // CMP 还是复位值 0，一启动就该一直是 0
                step(1, CTRL, 16'h0001, 0);
                verdict("S11", "pwm", 16'd0, {15'd0, g_pwm}, {15'd0, b_pwm});
            end
            3: begin                                // 数到 1，停，PERIOD 改成 0，再启动
                step(1, CTRL, 16'h0001, 0); step(1, CTRL, 16'h0000, 0); step(1, PERIOD, 16'h0000, 0); step(1, CTRL, 16'h0001, 0); step(0, NONE, 0, 0);
                reg_is("S6", COUNT, 16'h0000);
            end
            4: begin                                // 先捕获一个非零的数，再复位
                step(1, CTRL, 16'h0001, 0); step(0, NONE, 0, 0); step(0, NONE, 0, 1);
                rst = 1'b1; step(0, NONE, 0, 0); rst = 1'b0;
                reg_is("S1", CAPT, 16'h0000);
            end
            5: begin                                // cap 的上升沿和“清 GOT”撞在同一个沿上
                step(1, FLAG, 16'h0002, 1);
                reg_is("S15", FLAG, 16'h0002);
            end
            6: begin                                // 数满 4096
                step(1, CTRL, 16'h0001, 0);
                for (int i = 0; i < 4096; i++) step(0, NONE, 0, 0, 0);
                $display("  第 3 个沿到第 %0d 个沿  什么也不做", edges);
                reg_is("S6", COUNT, 16'h1000);
            end
            7: begin                                // PRESC = 1：两个周期才有一个节拍
                step(1, PRESC, 16'h0001, 0); step(1, CTRL, 16'h0001, 0); step(0, NONE, 0, 0);
                reg_is("S5", COUNT, 16'h0000);
            end
            8: begin                                // PERIOD = 0 的单次：下一个沿就结束，正好在那个沿上重新启动
                step(1, PERIOD, 16'h0000, 0); step(1, CTRL, 16'h0003, 0); step(1, CTRL, 16'h0001, 0);
                reg_is("S8", CTRL, 16'h0001);
            end
            9: begin                                // CMP 的最高位是 1
                step(1, CMP, 16'h8000, 0); step(1, CTRL, 16'h0001, 0);
                verdict("S11", "pwm", 16'd1, {15'd0, g_pwm}, {15'd0, b_pwm});
            end
            10: begin                               // 往没有定义的地址写
                step(1, NONE, 16'hFFFF, 0);
                reg_is("S3", CMP, 16'h0000);
            end
            11: begin                               // PERIOD = 0：每个沿都回零，正好在回零的沿上写 CMP
                step(1, PERIOD, 16'h0000, 0); step(1, CTRL, 16'h0001, 0); step(1, CMP, 16'h0001, 0);
                verdict("S10", "pwm", 16'd1, {15'd0, g_pwm}, {15'd0, b_pwm});
            end
            12: begin                               // 第一次捕获到 0，没清，COUNT = 1 时又来一次
                step(1, CTRL, 16'h0001, 1); step(0, NONE, 0, 0); step(0, NONE, 0, 1);
                reg_is("S13", CAPT, 16'h0000);
            end
            default: $fatal(1, "没有 %0d 号", no);
        endcase
        @(negedge clk);
        @(negedge clk);
        $finish(0);
    end
endmodule
