// 参考答案之二：随机测试台。随机数出题，参考模型给答案，
// 每个周期把 8 个地址和两根输出全部对一遍。
//   +seed=1    种子
//   +n=60000   跑多少个周期
//   +uniform   关掉所有旋钮，每一位都均匀随机（用来对比，看看旋钮值多少）
//   +short     不要长跑场景
//   +wave      写波形
`timescale 1ns/1ps
`include "ref_model.sv"
module tb_random;
    logic        clk = 1'b0, rst = 1'b1, we = 1'b0, cap = 1'b0;
    logic [2:0]  addr = 3'd0;
    logic [15:0] wdata = 16'd0, rdata, want;
    logic        pwm, irq, want_pwm, want_irq;

    ptimer    dut (.clk(clk), .rst(rst), .we(we), .addr(addr), .wdata(wdata),
                   .rdata(rdata), .cap(cap), .pwm(pwm), .irq(irq));
    ref_model mdl (.clk(clk), .rst(rst), .we(we), .addr(addr), .wdata(wdata),
                   .rdata(want), .cap(cap), .pwm(want_pwm), .irq(want_irq));
    always #5 clk = ~clk;

    int seed = 1, n = 60000, cycle = 0;
    bit uniform, short;

    // ── 随机数：xorshift32，同一个种子在哪个仿真器上都是同一串 ──
    logic [31:0] lfsr;
    function automatic int unsigned rnd(input int unsigned m);      // 0 到 m-1
        lfsr = lfsr ^ (lfsr << 13);
        lfsr = lfsr ^ (lfsr >> 17);
        lfsr = lfsr ^ (lfsr << 5);
        rnd = lfsr % m;
    endfunction
    function automatic bit chance(input int unsigned percent);
        chance = rnd(100) < percent;
    endfunction

    // ── 旋钮：每一段“场景”重新抽一次，忙的、闲的、爱捕获的轮着来 ──
    int left = 0, p_write, p_cap, p_reset;
    bit quiet = 1'b0;
    task automatic new_scene;
        quiet = 1'b0;
        left = 50 + rnd(200);
        case (rnd(4))
            0:       p_write = 3;
            1:       p_write = 15;
            2:       p_write = 40;
            default: p_write = 80;
        endcase
        p_cap   = chance(50) ? 5 : 40;
        p_reset = chance(30) ? 1 : 0;
        if (!short && chance(6)) begin      // 长跑：启动以后五千个周期不去碰它
            quiet = 1'b1;
            left  = 5000;
        end
    endtask

    // 一个“有意思”的 16 位数：小的、边界上的、和定时器现在的样子有关的
    function automatic logic [15:0] pick;
        case (rnd(8))
            0, 1, 2: pick = 16'(rnd(8));
            3:       pick = mdl.count + 16'(rnd(3)) - 16'd1;      // COUNT 附近
            4:       pick = mdl.use_period + 16'(rnd(3)) - 16'd1; // PERIOD 附近
            5:       pick = 16'h8000 + 16'(rnd(3)) - 16'd1;       // 符号位附近
            6:       pick = 16'(rnd(3)) - 16'd1;                  // 0xFFFF、0、1
            default: pick = 16'(rnd(65536));
        endcase
    endfunction

    // ── 出题 ──
    task automatic stim_uniform;
        we    = chance(50);
        addr  = 3'(rnd(8));
        wdata = 16'(rnd(65536));
        cap   = chance(50);
        rst   = rnd(256) == 0;
    endtask

    task automatic stim_knobs;
        if (left == 0) begin
            new_scene();
            if (quiet) begin                // 长跑的第一个周期：把定时器开起来
                we = 1'b1; addr = 3'd0; wdata = {9'd0, 3'(rnd(8)), 4'd1};
                cap = 1'b0; rst = 1'b0;
                return;
            end
        end
        left--;
        if (quiet) begin
            we = 1'b0; cap = chance(1); rst = 1'b0;
            return;
        end
        rst = rnd(100) < p_reset;
        if (chance(p_cap)) cap = ~cap;
        we = chance(p_write);
        case (rnd(20))
            0, 1, 2, 3, 4, 5: addr = 3'd0;
            6, 7:             addr = 3'd1;
            8, 9, 10:         addr = 3'd2;
            11, 12, 13:       addr = 3'd3;
            14, 15, 16, 17:   addr = 3'd6;
            default:          addr = 3'(rnd(8));
        endcase
        case (addr)
            3'd0:    wdata = {9'(rnd(2)), 3'(rnd(8)), 2'(rnd(4)),
                              chance(40), chance(75)};
            3'd1:    wdata = chance(60) ? 16'd0
                           : chance(80) ? 16'(rnd(4)) : 16'(rnd(65536));
            3'd6:    wdata = 16'(rnd(8));
            default: wdata = pick();
        endcase
    endtask

    // ── 功能覆盖：规格书里要紧的情形，各撞上了几次 ──
    int c_wrap, c_one, c_one_wr, c_wrap_cmp, c_wrap_per, c_got, c_lost;
    int c_setclr, c_shrink, c_4096, c_big, c_rst_run;
    logic was_en, was_one;
    always @(negedge clk) begin
        was_en  <= mdl.en;
        was_one <= mdl.one;
    end
    task automatic cover_point;             // 在沿之后、改输入之前调用
        if (rst) begin
            c_rst_run += was_en;
        end else begin
            c_wrap     += mdl.wrap;
            c_one      += mdl.wrap && was_one;
            c_one_wr   += mdl.wrap && was_one && we && addr == 3'd0;
            c_wrap_cmp += mdl.wrap && we && addr == 3'd3;
            c_wrap_per += mdl.wrap && we && addr == 3'd2;
            c_got      += mdl.rise;
            c_lost     += mdl.rise && mdl.f_lost;
            c_setclr   += we && addr == 3'd6
                          && ((mdl.wrap && wdata[0]) || (mdl.rise && wdata[1]));
            c_shrink   += !was_en && mdl.en && mdl.count > mdl.use_period;
            c_4096     += mdl.tick && mdl.count == 16'h1000;
            c_big      += mdl.en && mdl.use_cmp[15];
        end
    endtask

    // ── 出错时打印最近几次操作，免得一上来就要翻波形 ──
    string hist [0:7];
    task automatic remember;
        if (rst || we) begin
            for (int i = 0; i < 7; i++) hist[i] = hist[i+1];
            if (rst) hist[7] = $sformatf("第 %0d 个周期  复位", cycle);
            else     hist[7] = $sformatf("第 %0d 个周期  写 %0d 号 = %h",
                                         cycle, addr, wdata);
        end
    endtask

    task automatic wrong(input string what, input logic [15:0] got, exp);
        $display("最近的操作：");
        for (int i = 0; i < 8; i++)
            if (hist[i] != "") $display("    %s", hist[i]);
        $display("FAIL  random：种子 %0d，第 %0d 个周期之后 %s 是 %h，参考模型说 %h",
                 seed, cycle, what, got, exp);
        $fatal(1);
    endtask

    task automatic compare;
        we = 1'b0;                          // 离下一个沿还远，趁这时把寄存器扫一遍
        for (int a = 0; a < 8; a++) begin
            addr = 3'(a);
            #0.1;
            if (rdata !== want)
                case (a)
                    0: wrong("CTRL", rdata, want);
                    1: wrong("PRESC", rdata, want);
                    2: wrong("PERIOD", rdata, want);
                    3: wrong("CMP", rdata, want);
                    4: wrong("COUNT", rdata, want);
                    5: wrong("CAPT", rdata, want);
                    6: wrong("FLAG", rdata, want);
                    default: wrong("7 号地址", rdata, want);
                endcase
        end
        if (pwm !== want_pwm) wrong("pwm", {15'd0, pwm}, {15'd0, want_pwm});
        if (irq !== want_irq) wrong("irq", {15'd0, irq}, {15'd0, want_irq});
    endtask

    initial begin
        if ($value$plusargs("seed=%d", seed)) ;
        if ($value$plusargs("n=%d", n)) ;
        uniform = $test$plusargs("uniform") != 0;
        short   = $test$plusargs("short") != 0;
        if ($test$plusargs("wave")) begin
            $dumpfile("wave.vcd");
            $dumpvars(0, tb_random);
        end
        lfsr = 32'h9E3779B9 ^ (seed * 32'h01000193);
        repeat (2) @(negedge clk);
        while (cycle < n) begin
            if (uniform) stim_uniform();    // 下降沿之后出题
            else         stim_knobs();
            remember();
            @(posedge clk);
            #1;
            cover_point();
            compare();                      // 上升沿之后对答案
            cycle++;
            @(negedge clk);
        end
        $display("撞上过的情形：");
        $display("  回零：%0d 次；同时写 CMP：%0d 次；同时写 PERIOD：%0d 次",
                 c_wrap, c_wrap_cmp, c_wrap_per);
        $display("  单次结束：%0d 次；同时写 CTRL：%0d 次", c_one, c_one_wr);
        $display("  cap 的上升沿：%0d 次；其中丢失：%0d 次", c_got, c_lost);
        $display("  标志又置又清：%0d 次；运行中复位：%0d 次", c_setclr, c_rst_run);
        $display("  COUNT 走过 4096：%0d 次；CMP 的最高位是 1：%0d 个周期",
                 c_4096, c_big);
        $display("  启动时 COUNT 已经超过 PERIOD：%0d 次", c_shrink);
        $display("PASS  random：种子 %0d，%0d 个周期，每个周期比较 10 个值", seed, n);
        $finish;
    end
endmodule
