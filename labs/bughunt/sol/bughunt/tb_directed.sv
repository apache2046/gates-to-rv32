// 参考答案之一：定向自检测试台。规格书 16 条，一条一个任务，任务名就是条目号。
// 每个任务从复位开始；每条都挑边界值，凡是规格书提到“撞在一起”的，都让它们真的撞一次。
`timescale 1ns/1ps
module tb_directed;
    logic        clk = 1'b0, rst = 1'b0, we = 1'b0, cap = 1'b0;
    logic [2:0]  addr = 3'd0;
    logic [15:0] wdata = 16'd0, rdata;
    logic        pwm, irq;

    ptimer dut (.clk(clk), .rst(rst), .we(we), .addr(addr), .wdata(wdata),
                .rdata(rdata), .cap(cap), .pwm(pwm), .irq(irq));
    always #5 clk = ~clk;

    localparam logic [2:0] CTRL = 3'd0, PRESC = 3'd1, PERIOD = 3'd2, CMP = 3'd3,
                           COUNT = 3'd4, CAPT = 3'd5, FLAG = 3'd6, NONE = 3'd7;
    localparam logic [15:0] EN = 16'h0001, ONE = 16'h0002;      // CTRL 的位
    localparam logic [15:0] WRAP = 16'h0001, GOT = 16'h0002, LOST = 16'h0004;

    int checks = 0, cycles = 0;
    always @(posedge clk) cycles++;

    // ── 工具：每个任务都从时钟下降沿之后开始，到下降沿之后结束 ──
    task automatic cyc(input int n);
        repeat (n) @(negedge clk);
    endtask

    task automatic wr(input logic [2:0] a, input logic [15:0] d);
        we = 1'b1; addr = a; wdata = d;
        @(negedge clk);
        we = 1'b0;
    endtask

    task automatic fail(input string item, input string what,
                        input logic [15:0] got, input logic [15:0] want);
        $display("FAIL  directed：%s，%0t ns：%s 是 %h，应当是 %h",
                 item, $time, what, got, want);
        $fatal(1);
    endtask

    // 看一个寄存器。读是组合的，0.1 ns 就够，一个周期里可以看好几个
    task automatic see(input string item, input logic [2:0] a,
                       input logic [15:0] want);
        addr = a;
        #0.1;
        checks++;
        if (rdata !== want)
            case (a)
                CTRL:    fail(item, "CTRL", rdata, want);
                PRESC:   fail(item, "PRESC", rdata, want);
                PERIOD:  fail(item, "PERIOD", rdata, want);
                CMP:     fail(item, "CMP", rdata, want);
                COUNT:   fail(item, "COUNT", rdata, want);
                CAPT:    fail(item, "CAPT", rdata, want);
                FLAG:    fail(item, "FLAG", rdata, want);
                default: fail(item, "7 号地址", rdata, want);
            endcase
    endtask

    task automatic see_all(input string item,
                           input logic [15:0] v0, v1, v2, v3, v4, v5, v6);
        see(item, CTRL, v0);  see(item, PRESC, v1); see(item, PERIOD, v2);
        see(item, CMP, v3);   see(item, COUNT, v4); see(item, CAPT, v5);
        see(item, FLAG, v6);  see(item, NONE, 16'd0);
    endtask

    task automatic pins(input string item, input logic want_pwm, want_irq);
        checks += 2;
        if (pwm !== want_pwm) fail(item, "pwm", {15'd0, pwm}, {15'd0, want_pwm});
        if (irq !== want_irq) fail(item, "irq", {15'd0, irq}, {15'd0, want_irq});
    endtask

    task automatic restart;
        rst = 1'b1; we = 1'b0; cap = 1'b0;
        @(negedge clk);
        rst = 1'b0;
    endtask

    task automatic pulse;                           // cap 上来一个周期
        cap = 1'b1;
        @(negedge clk);
        cap = 1'b0;
    endtask

    // ── S1 复位：先看上电后的样子；再把每个寄存器都弄脏，运行到一半时复位，
    //    同时 we 和 cap 都不闲着 ──
    task automatic s1;
        restart();
        see_all("S1 上电复位", 0, 0, 16'hFFFF, 0, 0, 0, 0);
        pins("S1 上电复位", 0, 0);
        wr(PRESC, 16'd1); wr(PERIOD, 16'd9); wr(CMP, 16'd8);
        wr(CTRL, 16'h0073);                         // 启动，单次，三个中断都开
        cyc(5);
        pulse(); cyc(1); pulse();                   // GOT、LOST 都置 1，CAPT 非零
        see("S1 弄脏以后", FLAG, GOT | LOST);
        rst = 1'b1; we = 1'b1; addr = CMP; wdata = 16'h1234; cap = 1'b1;
        @(negedge clk);
        rst = 1'b0; we = 1'b0; cap = 1'b0;
        see_all("S1 运行中复位", 0, 0, 16'hFFFF, 0, 0, 0, 0);
        pins("S1 运行中复位", 0, 0);
    endtask

    // ── S2、S3 读写：没定义的位读 0；写只读的和没有的地址，谁都不许变 ──
    task automatic s3;
        restart();
        wr(PRESC, 16'hFFFF);  see("S3 写满", PRESC, 16'h00FF);
        wr(PERIOD, 16'hA5C3); see("S3 写满", PERIOD, 16'hA5C3);
        wr(CMP, 16'h5A3C);    see("S3 写满", CMP, 16'h5A3C);
        wr(CTRL, 16'hFFFE);   see("S3 写满", CTRL, 16'h0072);
        wr(PRESC, 16'd0); wr(CTRL, 16'h0071); cyc(3); wr(CTRL, 16'h0050);
        pulse(); cyc(1);                            // COUNT、CAPT、FLAG 都非零了
        see_all("S3 之前", 16'h0050, 0, 16'hA5C3, 16'h5A3C, 4, 4, GOT);
        for (int a = 4; a < 8; a++) begin
            if (a != 6) begin wr(3'(a), 16'hFFFF); wr(3'(a), 16'h0000); end
            else wr(FLAG, 16'h0000);
            see_all("S3 写了不该有效果的地址",
                    16'h0050, 0, 16'hA5C3, 16'h5A3C, 4, 4, GOT);
        end
        we = 1'b1; wdata = 16'h0F0F;
        see("S2 写的那个周期读到的还是旧值", CMP, 16'h5A3C);
        @(negedge clk);
        we = 1'b0;
        see("S2 下一个周期才是新值", CMP, 16'h0F0F);
    endtask

    // ── S5 节拍：PRESC 取 0、1、2、5、255，每个周期都看 COUNT ──
    task automatic s5(input int p);
        restart();
        wr(PRESC, 16'(p));
        wr(CTRL, EN);
        for (int i = 0; i < 3 * (p + 1); i++) begin
            see("S5 预分频", COUNT, 16'(i / (p + 1)));
            cyc(1);
        end
    endtask

    // ── S6 计数：PERIOD 取 4、0、65535。最后一种跑满 65536 个周期，
    //    顺便用大的 CMP 看 pwm（S11） ──
    task automatic s6;
        restart();
        wr(PERIOD, 16'd4); wr(CTRL, EN);
        for (int i = 0; i < 15; i++) begin
            see("S6 PERIOD=4", COUNT, 16'(i % 5));
            see("S6 PERIOD=4", FLAG, i < 5 ? 16'd0 : WRAP);
            cyc(1);
        end
        restart();
        wr(PERIOD, 16'd0); wr(CTRL, EN);
        see("S6 PERIOD=0", FLAG, 0);
        repeat (4) begin
            cyc(1);
            see("S6 PERIOD=0", COUNT, 0);
            see("S6 PERIOD=0", FLAG, WRAP);
        end
        restart();
        wr(CMP, 16'h9000); wr(CTRL, EN);
        for (int i = 0; i < 65539; i++) begin
            see("S6 PERIOD=65535", COUNT, 16'(i));
            pins("S11 CMP=0x9000", 16'(i) < 16'h9000, 0);
            cyc(1);
        end
        see("S6 PERIOD=65535", FLAG, WRAP);
    endtask

    // ── S7 停止：COUNT 保持；再启动接着数，预分频从头来。
    //    S4：停止的那个沿上如果正好有节拍，照样算数 ──
    task automatic s7;
        restart();
        wr(PRESC, 16'd2); wr(CTRL, EN);
        cyc(7);                             // COUNT = 2，这一格又过了 1 个周期
        wr(CTRL, 16'd0);
        repeat (6) begin
            see("S7 停住", COUNT, 2);
            pins("S7 停住", 0, 0);
            cyc(1);
        end
        wr(CTRL, EN);
        repeat (3) begin see("S7 接着数", COUNT, 2); cyc(1); end
        see("S7 接着数", COUNT, 3);
        wr(PERIOD, 16'd9); wr(CTRL, EN);    // 运行中再写一次 EN=1，不是重新启动
        see("S7 运行中写 EN=1", COUNT, 3);
        cyc(1);
        see("S7 运行中写 EN=1", COUNT, 4);
        cyc(2);
        wr(CTRL, 16'd0);                            // 这个沿上正好有节拍
        see("S4 停止和节拍撞在同一个沿", COUNT, 5);
    endtask

    // ── S8 单次：数完一圈自己停；能再来一次；结束的那个沿上软件写 CTRL，软件说了算 ──
    task automatic s8;
        restart();
        wr(PERIOD, 16'd3); wr(CMP, 16'd2);
        repeat (2) begin
            wr(CTRL, EN | ONE);
            for (int i = 0; i < 4; i++) begin
                see("S8 单次", COUNT, 16'(i));
                see("S8 单次", CTRL, EN | ONE);
                pins("S8 单次", i < 2, 0);
                cyc(1);
            end
            repeat (3) begin
                see("S8 结束后", CTRL, ONE);
                see("S8 结束后", COUNT, 0);
                see("S8 结束后", FLAG, WRAP);
                pins("S8 结束后", 0, 0);
                cyc(1);
            end
            wr(FLAG, WRAP);
        end
        wr(CTRL, EN | ONE); cyc(3);
        wr(CTRL, EN);                               // 单次结束和写 CTRL 同一个沿
        see("S8 撞上软件写", CTRL, EN);
        see("S8 撞上软件写", COUNT, 0);
        see("S8 撞上软件写", FLAG, WRAP);
        cyc(1);
        see("S8 撞上软件写", COUNT, 1);
    endtask

    // ── S9 生效值：跑到一半改三个寄存器，读出来是新值，这一圈仍按旧值；
    //    停下来改，立刻生效 ──
    task automatic s9;
        restart();
        wr(PRESC, 16'd1); wr(PERIOD, 16'd3); wr(CMP, 16'd2); wr(CTRL, EN);
        wr(PRESC, 16'd0); wr(PERIOD, 16'd5); wr(CMP, 16'd4);    // 已经过了 3 个周期
        see("S9 读到新值", PRESC, 0);
        see("S9 读到新值", PERIOD, 5);
        see("S9 读到新值", CMP, 4);
        for (int i = 3; i < 8; i++) begin
            see("S9 旧的一圈", COUNT, 16'(i / 2));
            pins("S9 旧的一圈", i / 2 < 2, 0);
            cyc(1);
        end
        for (int i = 0; i < 12; i++) begin
            see("S9 新的一圈", COUNT, 16'(i % 6));
            pins("S9 新的一圈", i % 6 < 4, 0);
            cyc(1);
        end
        cyc(2);
        wr(CTRL, 16'd0);                            // 停在 COUNT = 3
        wr(PERIOD, 16'd7); wr(CMP, 16'd1); wr(CTRL, EN);
        for (int i = 3; i < 8; i++) begin
            see("S9 停下来改", COUNT, 16'(i));
            pins("S9 停下来改", 0, 0);
            cyc(1);
        end
        see("S9 停下来改", COUNT, 0);
        pins("S9 停下来改", 1, 0);
    endtask

    // ── S10 写入正好撞上回零：新值从下一个周期起就用。三个寄存器各撞一次 ──
    task automatic s10;
        restart();
        wr(PERIOD, 16'd3); wr(CMP, 16'd1); wr(CTRL, EN);
        cyc(3);
        wr(CMP, 16'd3);
        for (int i = 0; i < 4; i++) begin
            pins("S10 撞上回零写 CMP", i < 3, 0);
            if (i < 3) cyc(1);
        end
        wr(PERIOD, 16'd1);
        for (int i = 0; i < 4; i++) begin
            see("S10 撞上回零写 PERIOD", COUNT, 16'(i % 2));
            if (i < 3) cyc(1);
        end
        wr(PRESC, 16'd2);
        for (int i = 0; i < 6; i++) begin
            see("S10 撞上回零写 PRESC", COUNT, 16'(i / 3));
            cyc(1);
        end
    endtask

    // ── S11 PWM：PERIOD = 4，CMP 从 0 到比 PERIOD 大，再加两个最高位为 1 的大数 ──
    task automatic s11(input logic [15:0] c);
        restart();
        wr(PERIOD, 16'd4); wr(CMP, c);
        pins("S11 没有启动", 0, 0);
        wr(CTRL, EN);
        for (int i = 0; i < 10; i++) begin
            pins("S11 占空比", 16'(i % 5) < c, 0);
            cyc(1);
        end
        wr(CTRL, 16'd0);
        pins("S11 停下以后", 0, 0);
    endtask

    // ── S12、S13 捕获：只认上升沿；停着也能捕获；没清又来就丢；
    //    复位结束时 cap 已经是 1 也算 ──
    task automatic s12;
        restart();
        wr(CTRL, EN); cyc(5);
        cap = 1'b1; cyc(1);
        see("S12 捕获", CAPT, 5);               see("S12 捕获", FLAG, GOT);
        cyc(3);                                     // 一直举着，不算新的上升沿
        see("S12 高电平不算", CAPT, 5);         see("S12 高电平不算", FLAG, GOT);
        cap = 1'b0; cyc(2);
        see("S12 下降沿不算", CAPT, 5);         see("S12 下降沿不算", FLAG, GOT);
        pulse();                                    // GOT 还没清
        see("S13 丢失", CAPT, 5);               see("S13 丢失", FLAG, GOT | LOST);
        wr(FLAG, GOT | LOST); cyc(1);
        pulse();
        see("S12 清掉以后再捕获", CAPT, 14);    see("S12 清掉以后再捕获", FLAG, GOT);
        wr(FLAG, GOT); wr(CTRL, 16'd0); cyc(3);
        pulse();
        see("S12 停着也捕获", CAPT, 17);        see("S12 停着也捕获", FLAG, GOT);
        cap = 1'b1; rst = 1'b1; cyc(2); rst = 1'b0;
        see("S1 复位压过捕获", FLAG, 0);
        cyc(1);
        see("S12 复位后 cap 已经是 1", FLAG, GOT);
        cap = 1'b0;
    endtask

    // 弄出任意一种 FLAG：先让三位都置 1，再清掉不要的。最后定时器是停着的
    task automatic make_flag(input logic [2:0] f, input logic [2:0] ie);
        restart();
        wr(PERIOD, 16'd1); wr(CTRL, EN); cyc(2);
        wr(CTRL, {9'd0, ie, 4'd0});
        pulse(); cyc(1); pulse();
        see("准备 FLAG", FLAG, WRAP | GOT | LOST);
        wr(FLAG, {13'd0, ~f});
    endtask

    // ── S14 清标志：八种掩码都试；S16 中断：八种 FLAG 乘八种 IE ──
    task automatic s14_s16;
        for (int f = 0; f < 8; f++)
            for (int ie = 0; ie < 8; ie++) begin
                make_flag(3'(f), 3'(ie));
                see("S14 只清写 1 的位", FLAG, 16'(f));
                pins("S16 中断", 0, |(3'(f) & 3'(ie)));
            end
    endtask

    // ── S15 同一个沿上又置又清：三个标志各撞一次 ──
    task automatic s15;
        restart();
        wr(PERIOD, 16'd3); wr(CTRL, EN);
        cyc(4); see("S15 准备", FLAG, WRAP);
        cyc(3); wr(FLAG, WRAP);                     // 清 WRAP 的沿正好回零
        see("S15 WRAP 又置又清", FLAG, WRAP);
        wr(CTRL, 16'd0); wr(FLAG, 16'h0007);
        pulse(); see("S15 准备", CAPT, 1); cyc(1);
        wr(CTRL, EN); wr(CTRL, 16'd0);              // COUNT 走到 2
        cap = 1'b1; wr(FLAG, GOT); cap = 1'b0;      // 清 GOT 的沿正好有上升沿
        see("S15 GOT 又置又清", FLAG, GOT);         // 算先清后捕获
        see("S15 GOT 又置又清", CAPT, 2);
        cyc(1); pulse(); cyc(1);
        see("S15 准备", FLAG, GOT | LOST);
        cap = 1'b1; wr(FLAG, LOST); cap = 1'b0;
        see("S15 LOST 又置又清", FLAG, GOT | LOST);
    endtask

    initial begin
        $timeformat(-9, 1, "", 0);
        if ($test$plusargs("wave")) begin
            $dumpfile("wave.vcd");
            $dumpvars(0, tb_directed);
        end
        @(negedge clk);
        s1();
        s3();
        s5(0); s5(1); s5(2); s5(5); s5(255);
        s7();
        s8();
        s9();
        s10();
        s11(16'd0); s11(16'd1); s11(16'd3); s11(16'd4); s11(16'd5);
        s11(16'h8000); s11(16'hFFFF);
        s12();
        s14_s16();
        s15();
        s6();                                       // 最长的放在最后
        $display("PASS  directed：%0d 处检查，%0d 个周期", checks, cycles);
        $finish;
    end
endmodule
