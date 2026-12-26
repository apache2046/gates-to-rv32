// PS/2 接收器的测试台：扮演一个键盘。
//   一 每个键都按一遍：单独按、连着 Shift 按。扫描码的表这里另写一份，不用 rtl/keys.txt
//   二 Ctrl、Caps Lock、方向键、一直按着不放（键盘自己重复送）、前面带 E0 的假 Shift
//   三 线路不好：时钟线上有毛刺、校验错、停止位错、一帧送到一半没了；坏的一个字节也不许送出去，后面好的一个也不许丢
//   四 时钟从 10 kHz 到 16.7 kHz；接收的一方反应慢，ready 隔很久才来
// 前三部分的时钟比真的键盘快四倍，省仿真的时间。
`timescale 1ns/1ps
module tb_ps2_kbd;
    logic clk = 1'b0, rst = 1'b1;
    always #20 clk = !clk;

    logic       ps2_clk = 1'b1, ps2_dat = 1'b1, valid, ready = 1'b1, bad;
    logic [7:0] data;
    ps2_kbd #(.KEYS("rtl/keys.hex")) dut (.clk, .rst, .ps2_clk, .ps2_dat, .valid, .data, .ready, .bad);

    // ── 收：收到的和应该收到的都记下来 ──
    logic [7:0] want [0:4095];
    int         n_want = 0, n_got = 0, n_bad = 0, errors = 0, lazy = 0;
    always @(posedge clk) begin
        ready <= (lazy == 0) || ($urandom_range(lazy) == 0);
        if (!rst && bad) n_bad++;
        if (!rst && valid && ready) begin
            if (n_got >= n_want) begin
                $display("FAIL  多出来一个字节 %h（%0t）", data, $realtime);
                errors++;
            end else if (data !== want[n_got]) begin
                $display("FAIL  第 %0d 个字节是 %h，应该是 %h（%0t）", n_got, data, want[n_got], $realtime);
                errors++;
            end
            n_got++;
        end
    end
    task expect_byte(input logic [7:0] b);
        want[n_want] = b;
        n_want++;
    endtask
    task expect_text(input string s);
        for (int i = 0; i < s.len(); i++) expect_byte(s[i]);
    endtask

    // ── 发 ── 一帧 11 位，数据在时钟高的时候换
    real half = 10_000.0, gap = 20_000.0;                   // 半个时钟，两帧之间歇多久，纳秒
    int  spikes = 0;                                        // 每半个时钟里撒几个毛刺
    task quiet(input real t);                               // 等，顺便撒毛刺：宽 1 – 3 微秒
        if (spikes == 0) #(t);
        else begin
            real used, w;
            used = 0;
            for (int i = 0; i < spikes; i++) begin
                w = 1_000.0 + $urandom_range(2_000);
                #(t / (spikes + 1) - 3_000.0);
                ps2_clk = !ps2_clk;
                #(w);
                ps2_clk = !ps2_clk;
                #(3_000.0 - w);
                used += t / (spikes + 1);
            end
            #(t - used);
        end
    endtask
    task frame(input logic [7:0] c, input int flip, input int bits);     // flip：把第几位弄反，−1 = 不弄；bits：只送这么多位
        logic [10:0] f;
        f = {1'b1, ~^c, c, 1'b0};
        if (flip >= 0) f[flip] = !f[flip];
        for (int i = 0; i < bits; i++) begin
            ps2_dat = f[i];
            quiet(half * 0.5);
            ps2_clk = 1'b0;
            quiet(half);
            ps2_clk = 1'b1;
            quiet(half * 0.5);
        end
        ps2_dat = 1'b1;
        #(gap);
    endtask
    task code(input logic [15:0] c);                        // 按下：可能带 E0
        if (c[15:8] != 8'h00) frame(c[15:8], -1, 11);
        frame(c[7:0], -1, 11);
    endtask
    task lift(input logic [15:0] c);
        if (c[15:8] != 8'h00) frame(c[15:8], -1, 11);
        frame(8'hf0, -1, 11);
        frame(c[7:0], -1, 11);
    endtask
    task tap(input logic [15:0] c);
        code(c);
        lift(c);
    endtask

    // 美式键盘的四排，和它们的扫描码
    string       low  [0:3], high [0:3];
    logic [7:0]  codes [0:3][0:13];
    initial begin
        low[0]  = "`1234567890-=\\";  high[0] = "~!@#$%^&*()_+|";
        low[1]  = "qwertyuiop[]";      high[1] = "QWERTYUIOP{}";
        low[2]  = "asdfghjkl;'";       high[2] = "ASDFGHJKL:\"";
        low[3]  = "zxcvbnm,./";        high[3] = "ZXCVBNM<>?";
        {codes[0][0], codes[0][1], codes[0][2], codes[0][3], codes[0][4], codes[0][5], codes[0][6], codes[0][7], codes[0][8], codes[0][9],
         codes[0][10], codes[0][11], codes[0][12], codes[0][13]} = 112'h0e_16_1e_26_25_2e_36_3d_3e_46_45_4e_55_5d;
        {codes[1][0], codes[1][1], codes[1][2], codes[1][3], codes[1][4], codes[1][5], codes[1][6], codes[1][7], codes[1][8], codes[1][9],
         codes[1][10], codes[1][11]} = 96'h15_1d_24_2d_2c_35_3c_43_44_4d_54_5b;
        {codes[2][0], codes[2][1], codes[2][2], codes[2][3], codes[2][4], codes[2][5], codes[2][6], codes[2][7], codes[2][8], codes[2][9],
         codes[2][10]} = 88'h1c_1b_23_2b_34_33_3b_42_4b_4c_52;
        {codes[3][0], codes[3][1], codes[3][2], codes[3][3], codes[3][4], codes[3][5], codes[3][6], codes[3][7], codes[3][8],
         codes[3][9]} = 80'h1a_22_21_2a_32_31_3a_41_49_4a;
    end

    task whole_row(input int r, input string s);            // 把一排键挨个敲一遍，s 是应该出来的字符
        for (int i = 0; i < s.len(); i++) begin
            expect_byte(s[i]);
            tap({8'h00, codes[r][i]});
        end
    endtask

    int    good_before;
    string s;
    initial begin
        $timeformat(-6, 1, " us", 0);
        if ($test$plusargs("wave")) begin
            $dumpfile("build/tb_ps2_kbd.vcd");
            $dumpvars(0, tb_ps2_kbd);
        end
        repeat (10) @(posedge clk);
        rst <= 1'b0;
        #(400_000.0);

        // 一
        for (int r = 0; r < 4; r++) whole_row(r, low[r]);
        code(16'h0012);                                     // 左 Shift 按住
        for (int r = 0; r < 4; r++) whole_row(r, high[r]);
        lift(16'h0012);
        expect_byte(8'h0d); tap(16'h005a);                  // 回车、退格、Tab、Esc、空格
        expect_byte(8'h7f); tap(16'h0066);
        expect_byte(8'h09); tap(16'h000d);
        expect_byte(8'h1b); tap(16'h0076);
        expect_byte(" ");   tap(16'h0029);
        tap(16'h0005);                                      // F1：表里没有，什么也不送
        tap(16'h0083);                                      // F7 是唯一一个大于 7f 的扫描码

        // 二
        code(16'h0014);                                     // Ctrl
        expect_byte(8'h03); tap({8'h00, codes[3][2]});      // Ctrl-C
        expect_byte(8'h01); tap({8'h00, codes[2][0]});      // Ctrl-A
        expect_byte("1");   tap({8'h00, codes[0][1]});      // Ctrl-1 没有特别的意思
        lift(16'h0014);
        expect_byte(8'h1b); expect_text("[A"); tap(16'he075);
        expect_byte(8'h1b); expect_text("[B"); tap(16'he072);
        expect_byte(8'h1b); expect_text("[C"); tap(16'he074);
        expect_byte(8'h1b); expect_text("[D"); tap(16'he06b);
        expect_byte(8'h1b); expect_text("[3~"); tap(16'he071);
        expect_text("8246."); tap(16'h0075); tap(16'h0072); tap(16'h006b); tap(16'h0074); tap(16'h0071);      // 小键盘上同样的码，没有 E0
        tap(16'h0058);                                      // Caps Lock：只管字母
        expect_text("Q1"); tap({8'h00, codes[1][0]}); tap({8'h00, codes[0][1]});
        code(16'h0059);                                     // 右 Shift：和 Caps Lock 抵消
        expect_text("q!"); tap({8'h00, codes[1][0]}); tap({8'h00, codes[0][1]});
        lift(16'h0059);
        repeat (4) code(16'h0058);                          // 按住 Caps Lock 不放：只翻转一次。重复的次数要是双数，不然翻来翻去也正好对
        lift(16'h0058);
        expect_text("w"); tap({8'h00, codes[1][1]});
        frame(8'he0, -1, 11); frame(8'h12, -1, 11);         // 有的键盘按方向键时，前面送一个假的 Shift：E0 12
        expect_text("w"); tap({8'h00, codes[1][1]});
        expect_text("eeeee");                               // 按住不放
        repeat (5) code({8'h00, codes[1][2]});
        lift({8'h00, codes[1][2]});

        // 三
        good_before = n_bad;
        for (int flip = 0; flip < 11; flip++) begin         // 每一位都错一次：起始位、8 个数据位、校验位、停止位
            frame(codes[2][3], flip, 11);
            #(400_000.0);
            expect_byte("k"); tap({8'h00, codes[2][7]});
        end
        if (n_bad != good_before + 11) begin
            $display("FAIL  弄坏了 11 帧，bad 只响了 %0d 次", n_bad - good_before);
            errors++;
        end
        for (int bits = 1; bits < 11; bits++) begin         // 送到一半没了，歇一会儿再来
            frame(codes[2][3], -1, bits);
            #(400_000.0);
            expect_byte("l"); tap({8'h00, codes[2][8]});
        end
        spikes = 2;
        half   = 40_000.0;
        expect_text("zxcv");
        for (int i = 0; i < 4; i++) tap({8'h00, codes[3][i]});
        spikes = 0;

        // 四
        lazy = 200;
        gap  = 200_000.0;
        for (int i = 0; i < 20; i++) begin
            half = 30_000.0 + $urandom_range(20_000);       // 60 – 100 微秒一位
            s = low[i % 4];
            expect_byte(s[i % 10]);
            tap({8'h00, codes[i % 4][i % 10]});
        end
        #(2_000_000.0);
        if (n_got != n_want) begin
            $display("FAIL  应该收到 %0d 个字节，只收到 %0d 个", n_want, n_got);
            errors++;
        end
        if (errors != 0) $fatal(1, "FAIL  tb_ps2_kbd：%0d 处错误", errors);
        $display("PASS  tb_ps2_kbd：%0d 个字节都对，%0d 个坏帧都扔掉了", n_got, n_bad);
        $finish;
    end
    initial begin
        #(2_000_000_000.0);
        $fatal(1, "FAIL  tb_ps2_kbd：超时");
    end
endmodule
