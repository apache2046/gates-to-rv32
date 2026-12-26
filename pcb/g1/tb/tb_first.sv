// 第一次通电：照着人的次序，一步量一样东西。每一步先打印用到哪几个器件，不对就停下来，所以停在哪一步，就该看哪里。
// 板子是 KiCad 的网表变成的 g1_board；插座外面的电脑、显示器、键盘、存储卡用 computer/sim/parts/ 里的模型。
//   +flash=文件 +sdcard=文件 +burn=文件   flash 和存储卡的内容、要烧写的映像，computer/ 里做的
//   +quick   复位芯片、晶振不等那么久        +own   座子里是我们自己的芯片（变体 C）
// 把每一只引脚都用一遍的完整剧情是 computer/tb/tb_board.sv，这一个只求快。
`timescale 1ns / 1ps

module tb_first;
    logic       plugged = 1'b0;
    wire        v5 = plugged, gnd = 1'b0;
    wire        dp, dm, hs, vs, kbd_dat, kbd_clk, sound;
    wire        sd_dat2, sd_cs, sd_cmd, sd_clk, sd_dat0, sd_dat1;
    wire  [5:0] ext;
    wire  [4:0] vga_gnd;
    wire        kbd_gnd, kbd_5v, sd_gnd, sd_3v3;
    wire real   red, green, blue;
    pulldown (weak0) (dp);                             // 电脑那一头的 15 千欧
    pulldown (weak0) (dm);

    g1_board board (
        .J1_VBUS(v5), .J1_GND(gnd), .J1_DP(dp), .J1_DM(dm),
        .J2_1(red), .J2_2(green), .J2_3(blue), .J2_13(hs), .J2_14(vs),
        .J2_5(vga_gnd[0]), .J2_6(vga_gnd[1]), .J2_7(vga_gnd[2]), .J2_8(vga_gnd[3]),
        .J2_10(vga_gnd[4]),
        .J3_1(kbd_dat), .J3_3(kbd_gnd), .J3_4(kbd_5v), .J3_5(kbd_clk),
        .J4_1(sd_dat2), .J4_2(sd_cs), .J4_3(sd_cmd), .J4_4(sd_3v3),
        .J4_5(sd_clk), .J4_6(sd_gnd), .J4_7(sd_dat0), .J4_8(sd_dat1),
        .J5_T(sound), .J6_3(ext[0]), .J6_4(ext[1]), .J6_5(ext[2]),
        .J6_6(ext[3]), .J6_7(ext[4]), .J6_8(ext[5])
    );
    vga_monitor screen (
        .p1_red(red), .p2_green(green), .p3_blue(blue), .p4_nc(), .p5_gnd(vga_gnd[0]),
        .p6_red_gnd(vga_gnd[1]), .p7_green_gnd(vga_gnd[2]), .p8_blue_gnd(vga_gnd[3]), .p9_5v(),
        .p10_sync_gnd(vga_gnd[4]), .p11_nc(), .p12_sda(), .p13_hsync(hs), .p14_vsync(vs), .p15_scl()
    );
    ps2_keyboard keyboard (
        .p1_data(kbd_dat), .p2_nc(), .p3_gnd(kbd_gnd), .p4_vcc(kbd_5v), .p5_clock(kbd_clk), .p6_nc()
    );
    sd_card card (
        .p1_dat2(sd_dat2), .p2_dat3_cs(sd_cs), .p3_cmd_di(sd_cmd), .p4_vdd(sd_3v3),
        .p5_clk(sd_clk), .p6_vss(sd_gnd), .p7_dat0_do(sd_dat0), .p8_dat1(sd_dat1)
    );

    // ── 一步一步 ──
    int n = 0;
    task automatic step(input string what, input string parts);
        n++;
        $display("\n%8.2f ms  第 %0d 步  %s（%s）", $realtime / 1.0e6, n, what, parts);
    endtask
    task automatic need(input bit ok, input string why);
        if (!ok) $fatal(1, "FAIL  第 %0d 步：%s", n, why);
    endtask
    // 每 1 µs 看一眼，最多等 ms 毫秒；等不到就停在这一步
    `define UNTIL(what, ms, why) \
        begin for (int i = 0; i < (ms) * 1000 && !(what); i++) #(1_000.0); need(what, why); end

    realtime t12 = 0, t33 = 0;
    int      ticks = 0;
    always @(posedge board.P1V2)  t12 = $realtime;
    always @(posedge board.P3V3)  t33 = $realtime;
    always @(posedge board.CLK25) ticks++;

    string image, name;
    int    wait_ms;
    initial begin
        name    = ($test$plusargs("own") != 0) ? "G1C" : "G1F";
        wait_ms = ($test$plusargs("quick") != 0) ? 20 : 600;
        #(1_000.0) plugged = 1'b1;

        step("插上 USB，三路电源", "F1 U6 U5 U8");
        `UNTIL(board.P5V === 1'b1, 1, "保险丝后面没有 5 V")
        `UNTIL(board.P1V2 === 1'b1, 3, "没有 1.2 V")
        `UNTIL(board.P3V3 === 1'b1, 5, "没有 3.3 V")
        need(t33 > t12, "3.3 V 比 1.2 V 先来");
        $display("             1.2 V 在 %.2f ms，3.3 V 在 %.2f ms", t12 / 1.0e6, t33 / 1.0e6);

        step("复位松开，时钟起振", "U7 R18 SW6，Y1 R17");
        #(1_000.0);
        need(board.RST_N === 1'b0 || $test$plusargs("own") != 0, "电刚来，复位就已经松开了");
        `UNTIL(board.RST_N === 1'b1, wait_ms, "RST_N 一直没有升起来")
        ticks = 0;
        #(10_000.0)
        need(ticks >= 249 && ticks <= 251, $sformatf("10 µs 里时钟跳了 %0d 次，应当是 250", ticks));

        step("从 flash 配置，DONE 亮", "U2 R50 R5 R7 R19 D3 Q3");
        `UNTIL(board.DONE === 1'b1, wait_ms, "DONE 没有升起来")
        need(board.D3.lit === 1'b1, "DONE 是高的，灯没有亮");

        step("电脑认出 USB 设备", "J1 U10 U4 R10 R11 FB1 FB2");
        need(dp === 1'b1 && dm === 1'b0, $sformatf("D+ 是 %b，D- 是 %b", dp, dm));

        if ($value$plusargs("burn=%s", image)) begin
            step("电脑烧写 flash，读回来比较", "U9 R13 R14");
            board.U4.program_file(image, 24'hf0_0000);  // 最后 1 MB 没有人用；写在别处会盖掉程序
            `UNTIL(board.DONE === 1'b1, wait_ms, "烧完松开复位，DONE 没有再亮")
        end

        step("控制台上的问候", "R12 R15 R16");
        board.U4.console.expect_text(name, 60.0e6);
        board.U4.console.expect_text("> ", 80.0e6);

        step("屏幕上的问候", "J2 R22 – R29");
        screen.expect_text("Type ? for help.", 60);

        step("在键盘上敲 s 0，字回到控制台和屏幕", "J3 Q1 Q2 R30 – R33");
        keyboard.type_text("s 0\n");
        board.U4.console.expect_text("s 0", 20.0e6);

        step("读存储卡的第 0 块", "J4 R34 – R38");
        for (int i = 0; i < 400 && board.U4.console.n < board.U4.console.heard + 9; i++)
            #(100_000.0);
        $display("");
        board.U4.console.expect_text("000 ", 30.0e6);
        screen.expect_text("s 0", 60);

        $display("\nPASS  tb_first：%.1f ms，%0d 步都对", $realtime / 1.0e6, n);
        $finish(0);
    end
endmodule
