// 插在 J2 上的显示器，DE-15 插头，每根针一个端口。红绿蓝三根是模拟信号，端口的类型是 real，单位伏；怎么从引脚算出来，见 vga_level.sv。
// 0 – 0.7 伏分成四档，正好是芯片的两位；离哪一档都超过 TOL 就报错。
// 它只认同步信号：行同步下降沿之后 144 个像素开始有画面，场同步下降沿之后第 35 行开始有画面，每个像素在正中间采样。
// 频率、宽度不对，消隐的时候颜色线不黑（真的显示器拿那一段当黑色的标准），都报错。
// 信号断了（芯片在复位、在配置）它不报错，和真的显示器一样黑屏，等信号回来再重新对上；断过几次，看 losses。
// 没有字库就认不出字，所以要告诉它 font.hex 在哪里：FONT 或 +font=文件。
//   screen.show();                    把画面上的 25 行字打印出来
//   screen.expect_text("login:", 毫秒数);  等画面上出现这段字
//   screen.ink("red")                 画面上这段字是什么颜色：{红, 绿, 蓝}，各两位
//   screen.save("shot.ppm");          存一张图
`timescale 1ns/1ps
module vga_monitor #(
    parameter      FONT = "computer/rtl/font.hex",
    parameter real TOL  = 0.04
) (
    input real p1_red,
    input real p2_green,
    input real p3_blue,
    inout wire p4_nc,
    input wire p5_gnd,
    input wire p6_red_gnd,
    input wire p7_green_gnd,
    input wire p8_blue_gnd,
    inout wire p9_5v,
    input wire p10_sync_gnd,
    inout wire p11_nc,
    inout wire p12_sda,
    input wire p13_hsync,
    input wire p14_vsync,
    inout wire p15_scl
);
    localparam realtime PIXEL = 40.0;                    // 25 MHz
    logic [5:0]   frame [0:640*480-1];                   // 正在扫的这一幅
    logic [5:0]   shown [0:640*480-1];                   // 上一幅，完整的
    logic [7:0]   font [0:2047];
    int           frames = 0, line = 0, lines = 0, losses = 0, first;
    realtime      t_hs = 0, t_vs = 0;
    logic         synced = 1'b0;
    // 没有人推的同步线，被显示器里的上拉电阻拉高
    wire          h = (p13_hsync === 1'bz) ? 1'b1 : p13_hsync;
    wire          v = (p14_vsync === 1'bz) ? 1'b1 : p14_vsync;
    string        path;
    initial begin
        if (!$value$plusargs("font=%s", path)) path = FONT;
        $readmemh(path, font);
        for (int i = 0; i < 640 * 480; i++) shown[i] = 6'd0;
    end
    task automatic wrong(input string what);
        $fatal(1, "FAIL  显示器：%0t，%s", $realtime, what);
    endtask
    // 一行里面的毛病先记下，等下一个行同步按时来了才算数：芯片正好在这一行里复位，看起来也是这个样子
    string        suspect = "";
    task automatic complain(input string what);
        if (suspect.len() == 0) suspect = $sformatf("%0t，%s", $realtime, what);
    endtask

    // ── 三种颜色各是哪一档 ── 电压变了才算一次；对不对，等到采样的时候再说：两个像素之间乱一下不要紧
    logic [1:0] r = 2'd0, g = 2'd0, b = 2'd0;
    logic [2:0] off = 3'd0;
    function automatic logic [2:0] judge(input real x);          // {离得太远, 第几档}
        int k;
        begin
            k     = (x < 0.7 / 6.0) ? 0 : (x < 0.7 / 2.0) ? 1 : (x < 0.7 * 5.0 / 6.0) ? 2 : 3;
            judge = {(x - k * 0.7 / 3.0 > TOL) || (x - k * 0.7 / 3.0 < -TOL), 2'(k)};
        end
    endfunction
    always @(p1_red)   {off[2], r} = judge(p1_red);
    always @(p2_green) {off[1], g} = judge(p2_green);
    always @(p3_blue)  {off[0], b} = judge(p3_blue);
    task automatic sample(output logic [5:0] d);
        begin
            d = {r, g, b};
            if (off != 3'd0)
                complain($sformatf("红绿蓝是 %0.3f、%0.3f、%0.3f 伏，不在 0、0.233、0.467、0.7 这四档上", p1_red, p2_green, p3_blue));
        end
    endtask

    // 三行没有同步：信号断过，从头对起。两种同步信号的下降沿都要先问这一句：芯片刚配置好的那一刻，两根线一起落下来，谁先谁后说不准
    task automatic alive();
        if ($realtime - t_hs > 100_000.0) begin
            if (lines > 2) losses++;
            lines   = 0;
            synced  = 1'b0;
            suspect = "";
        end
    endtask

    // ── 每一行：从行同步的下降沿量起，自己数像素 ──
    logic [5:0] dot;
    always @(negedge h) begin
        alive();
        if (suspect.len() != 0) $fatal(1, "FAIL  显示器：%s", suspect);
        if (lines > 2 && ($realtime - t_hs < 31_900.0 || $realtime - t_hs > 32_100.0))
            wrong($sformatf("一行有 %0.2f 微秒，应该是 32", ($realtime - t_hs) / 1000.0));
        t_hs = $realtime;
        line++;
        lines++;
        if (synced && line >= 35 && line < 35 + 480) begin       // 场同步落下以后的第 35 个行同步，后面跟着的就是画面的第 0 行
            first = (line - 35) * 640;
            #(120.5 * PIXEL);
            sample(dot);
            if (dot != 6'd0) complain("消隐的时候，颜色线应该是黑的");
            #(24.0 * PIXEL);
            for (int x = 0; x < 640; x++) begin
                sample(dot);
                frame[first + x] = dot;
                #(PIXEL);
            end
        end
    end
    always @(posedge h) if (lines > 2 && ($realtime - t_hs < 3_800.0 || $realtime - t_hs > 3_880.0))
        complain($sformatf("行同步宽 %0.2f 微秒，应该是 3.84", ($realtime - t_hs) / 1000.0));
    always @(negedge v) begin
        alive();
        if ({p5_gnd, p6_red_gnd, p7_green_gnd, p8_blue_gnd, p10_sync_gnd} !== 5'd0) wrong("插头上的五根地线没有都接到地");
        if (synced) begin
            if ($realtime - t_vs < 16_790_000.0 || $realtime - t_vs > 16_810_000.0) wrong("一场不是 16.8 毫秒");
            for (int i = 0; i < 640 * 480; i++) shown[i] = frame[i];
            frames++;
        end
        synced = (lines > 2);
        t_vs   = $realtime;
        line   = 0;
    end

    // ── 从画面里认字：每一格 8 × 16 个点，和字库比。光标、反色的字也认得 ──
    function automatic logic [7:0] letter(input int row, input int col);
        logic [127:0] dots, glyph;
        logic [5:0]   back;
        logic [7:0]   found;
        begin
            back = shown[(40 + row * 16) * 640 + col * 8];
            for (int y = 0; y < 16; y++)
                for (int x = 0; x < 8; x++) dots[127 - y * 8 - x] = (shown[(40 + row * 16 + y) * 640 + col * 8 + x] != back);
            found = "?";
            for (int c = 32; c < 128; c++) begin
                for (int y = 0; y < 16; y++) glyph[127 - y * 8 -: 8] = font[c * 16 + y];
                if (glyph == dots || glyph == ~dots) found = c[7:0];
            end
            letter = found;
        end
    endfunction
    task automatic show();
        for (int row = 0; row < 25; row++) begin
            for (int col = 0; col < 80; col++) $write("%c", letter(row, col));
            $write("\n");
        end
    endtask
    function automatic int find(input string s);                 // 这段字从第几格开始；画面上没有，就是 −1
        logic [7:0] text [0:1999];
        bit         same;
        begin
            find = -1;
            for (int i = 0; i < 2000; i++) text[i] = letter(i / 80, i % 80);
            for (int at = 0; find < 0 && at + s.len() <= 2000; at++) begin
                same = 1'b1;
                for (int i = 0; i < s.len(); i++) if (text[at + i] !== s[i]) same = 1'b0;
                if (same) find = at;
            end
        end
    endfunction
    function automatic logic [5:0] ink(input string s);          // 看它的第一个字；画面上没有，就是不定
        int at, first_dot;
        begin
            ink = 6'bxxxxxx;
            at  = find(s);
            if (at >= 0) begin
                first_dot = (40 + at / 80 * 16) * 640 + at % 80 * 8;
                for (int i = 0; i < 128; i++)
                    if (shown[first_dot + i / 8 * 640 + i % 8] != shown[first_dot]) ink = shown[first_dot + i / 8 * 640 + i % 8];
            end
        end
    endfunction
    task automatic expect_text(input string s, input int milliseconds);
        realtime t0;
        int      seen;
        bit      found;
        begin
            t0    = $realtime;
            found = 1'b0;
            seen  = -1;
            while (!found) begin
                if (frames != seen) begin
                    seen  = frames;
                    found = (find(s) >= 0);
                end
                if (!found) begin
                    if ($realtime - t0 > milliseconds * 1.0e6) begin
                        show();
                        $fatal(1, "FAIL  显示器：等了 %0d 毫秒，屏幕上没有出现“%s”", milliseconds, s);
                    end
                    #(1_000_000.0);
                end
            end
        end
    endtask
    task automatic save(input string file);                      // PPM：一个文字的头，后面每个像素三个字节
        int fd;
        begin
            fd = $fopen(file, "wb");
            $fwrite(fd, "P6 640 480 255\n");
            for (int i = 0; i < 640 * 480; i++) $fwrite(fd, "%c%c%c", 8'h55 * shown[i][5:4], 8'h55 * shown[i][3:2], 8'h55 * shown[i][1:0]);
            $fclose(fd);
        end
    endtask
endmodule
