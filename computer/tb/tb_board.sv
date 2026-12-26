// 一块刚焊好的板子，第一次通电（Icarus）。这里只碰板子外面的东西：插座、按键、灯。板子是模块 g1_board：
//   现在是 tb/g1_board.sv，照 pins.csv 手工接的；画好以后换成 KiCad 的网表生成的那一份，端口、位号都一样，这个文件不用改。
//
// 剧情：插上 USB → 从 flash 配置 → 监控程序 → 在键盘上敲 r 8 运行自检：照它说的看灯、按键，听声音，看扩展口 → 屏幕上报告全部通过
//       → 按复位键，从头再来 → 电脑用 USB 线把 1 号程序换掉，机器自己重启，跑的是新的
//   +flash=文件     flash 的内容（$readmemh，每个数一个字）        +sdcard=文件   存储卡的内容（每个数一个字节）
//   +burn=文件      最后往 flash 里烧的映像；不写就没有这一步      +quick         复位芯片、晶振不等那么久（真的要等 240 毫秒）
//   +fullconfig     位流从头到尾取一遍，不只取开头                  +wave          写波形        +ppm   存一张屏幕的图
//   +own            U1 的座子里装的是我们自己的芯片（变体 C，sim/own_chip.py），不是 FPGA。板子一根线也不用改
`timescale 1ns/1ps
module tb_board;
    // ── 插在板子上的东西 ──
    logic plugged = 1'b0;
    wire  v5 = plugged, gnd = 1'b0;
    wire  usb_dp, usb_dm, hs, vs, kbd_dat, kbd_clk, kbd_gnd, kbd_vcc, sound;
    wire  sd_dat2, sd_cs, sd_cmd, sd_vdd, sd_clk, sd_gnd, sd_dat0, sd_dat1, ext_v33, ext_gnd;
    wire  [4:0] vga_gnd;
    wire  [5:0] ext;
    wire real   red, green, blue;
    pulldown (weak0) (usb_dp);               // 电脑那一头：两根数据线各有一个 15 千欧的下拉电阻，设备的 1.5 千欧上拉压得过它
    pulldown (weak0) (usb_dm);

    g1_board board (
        .J1_VBUS(v5), .J1_GND(gnd), .J1_DP(usb_dp), .J1_DM(usb_dm),
        .J2_1(red), .J2_2(green), .J2_3(blue), .J2_13(hs), .J2_14(vs),
        .J2_5(vga_gnd[0]), .J2_6(vga_gnd[1]), .J2_7(vga_gnd[2]), .J2_8(vga_gnd[3]), .J2_10(vga_gnd[4]),
        .J3_1(kbd_dat), .J3_3(kbd_gnd), .J3_4(kbd_vcc), .J3_5(kbd_clk),
        .J4_1(sd_dat2), .J4_2(sd_cs), .J4_3(sd_cmd), .J4_4(sd_vdd), .J4_5(sd_clk), .J4_6(sd_gnd), .J4_7(sd_dat0), .J4_8(sd_dat1),
        .J5_T(sound),
        .J6_1(ext_v33), .J6_2(ext_gnd), .J6_3(ext[0]), .J6_4(ext[1]), .J6_5(ext[2]), .J6_6(ext[3]), .J6_7(ext[4]), .J6_8(ext[5])
    );
    vga_monitor screen (
        .p1_red(red), .p2_green(green), .p3_blue(blue), .p4_nc(), .p5_gnd(vga_gnd[0]), .p6_red_gnd(vga_gnd[1]),
        .p7_green_gnd(vga_gnd[2]), .p8_blue_gnd(vga_gnd[3]), .p9_5v(), .p10_sync_gnd(vga_gnd[4]), .p11_nc(), .p12_sda(),
        .p13_hsync(hs), .p14_vsync(vs), .p15_scl()
    );
    ps2_keyboard keyboard (.p1_data(kbd_dat), .p2_nc(), .p3_gnd(kbd_gnd), .p4_vcc(kbd_vcc), .p5_clock(kbd_clk), .p6_nc());
    sd_card card (
        .p1_dat2(sd_dat2), .p2_dat3_cs(sd_cs), .p3_cmd_di(sd_cmd), .p4_vdd(sd_vdd),
        .p5_clk(sd_clk), .p6_vss(sd_gnd), .p7_dat0_do(sd_dat0), .p8_dat1(sd_dat1)
    );

    // ── 看和听 ──
    wire  [2:0] lamps = {board.D1.red, board.D1.green, board.D1.blue};
    logic [5:0] seen [0:31];                 // 扩展口上出现过的样子，按先后
    int         n_seen = 0, beats = 0;
    always @(ext) if (^ext !== 1'bx) begin   // 六根都有人推的时候才算
        if (n_seen < 32) seen[n_seen] = ext;
        n_seen++;
    end
    always @(posedge sound) beats++;

    // 按一下 SWk：1 上  2 下  3 左  4 右  5 A  6 复位。按 3 毫秒，比真人快十倍；再短，程序可能还在往串口送字，根本没有看见
    task automatic push(input int k);
        begin
            case (k)
                1:       board.SW1.pressed = 1'b1;
                2:       board.SW2.pressed = 1'b1;
                3:       board.SW3.pressed = 1'b1;
                4:       board.SW4.pressed = 1'b1;
                5:       board.SW5.pressed = 1'b1;
                default: board.SW6.pressed = 1'b1;
            endcase
            #(3_000_000.0);
            if (k == 6 && board.DONE !== 1'b0) $fatal(1, "FAIL  按着复位键，DONE 没有灭");
            board.SW1.pressed = 1'b0;
            board.SW2.pressed = 1'b0;
            board.SW3.pressed = 1'b0;
            board.SW4.pressed = 1'b0;
            board.SW5.pressed = 1'b0;
            board.SW6.pressed = 1'b0;
        end
    endtask
    task automatic step(input string prompt, input logic [2:0] want, input int k);       // 自检的一步：等它问，看灯，按键
        begin
            board.U4.console.expect_text(prompt, 60.0e6);
            if (lamps !== want) $fatal(1, "FAIL  tb_board：它说“%s”，亮着的灯是 红%b 绿%b 蓝%b", prompt, lamps[2], lamps[1], lamps[0]);
            push(k);
            board.U4.console.expect_text(": ok", 60.0e6);
        end
    endtask

    task automatic color(input string word, input logic [5:0] want);                    // 屏幕上这个词应当是什么颜色
        if (screen.ink(word) !== want)
            $fatal(1, "FAIL  tb_board：屏幕上的“%s”应当是 %b，现在是 %b（红、绿、蓝各两位）", word, want, screen.ink(word));
    endtask
    int patience;                            // 等 DONE 亮，最多等几个 0.1 毫秒
    task automatic wait_done();
        begin
            for (int i = 0; i < patience && board.DONE !== 1'b1; i++) #(100_000.0);
            if (board.DONE !== 1'b1) $fatal(1, "FAIL  tb_board：DONE 没有亮，它是 %b；RST_N 是 %b", board.DONE, board.RST_N);
        end
    endtask

    // ── 剧情 ──
    string image = "", name;                 // name：开机时它应当说自己是谁
    initial begin
        name = ($test$plusargs("own") != 0) ? "G1C" : "G1F";
        $timeformat(-6, 1, " us", 0);
        if ($test$plusargs("wave")) begin
            $dumpfile("computer/build/tb_board.vcd");
            $dumpvars(0, tb_board);
        end
        patience = ($test$plusargs("quick") != 0 && $test$plusargs("fullconfig") == 0) ? 200 : 6000;
        #(1_000.0) plugged = 1'b1;
        #(500_000.0) wait_done();
        $display("[%0t：DONE 亮了]", $realtime);
        if (usb_dp !== 1'b1 || usb_dm !== 1'b0) $fatal(1, "FAIL  tb_board：电脑没有认出 USB 设备：D+ 是 %b，D− 是 %b", usb_dp, usb_dm);
        if (ext_v33 !== 1'b1 || ext_gnd !== 1'b0) $fatal(1, "FAIL  tb_board：扩展口的电源和地不对");
        board.U4.console.expect_text(name, 40.0e6);
        board.U4.console.expect_text("Type ? for help.", 80.0e6);
        board.U4.console.expect_text("> ", 5.0e6);
        keyboard.type_text("r 8\n");
        step("? press UP", 3'b100, 1);       // 问号前面的那个词带颜色，词和问号之间夹着转义序列
        step("? press DOWN", 3'b010, 2);
        step("? press LEFT", 3'b001, 3);
        step("? press RIGHT", 3'b111, 4);
        board.U4.console.expect_text("? press A", 60.0e6);
        beats = 0;
        #(4_000_000.0);
        if (beats < 3 || beats > 5) $fatal(1, "FAIL  tb_board：插座上应当有 1 千赫的声音，4 毫秒里却跳了 %0d 次", beats);
        n_seen = 0;
        push(5);
        board.U4.console.expect_text("EXT: ok", 60.0e6);
        for (int i = 0; i < 12; i++)
            if (seen[i] !== (i < 6 ? 6'd1 << i : ~(6'd1 << (i - 6)))) $fatal(1, "FAIL  tb_board：扩展口上的第 %0d 个样子是 %b", i, seen[i]);
        board.U4.console.expect_text("9 of 9 ok", 100.0e6);
        screen.expect_text("G1 monitor. Type ? for help.", 60);
        screen.expect_text("9 of 9 ok", 60);
        color("9 of 9 ok", 6'b10_10_10);
        color("red", 6'b11_01_01);
        color("green", 6'b01_11_01);
        color("blue", 6'b01_01_11);
        color("all three", 6'b11_11_11);
        color("sound", 6'b10_01_00);         // 棕色
        $display("\n[%0t：屏幕上是]", $realtime);
        screen.show();
        if ($test$plusargs("ppm")) screen.save("computer/build/tb_board.ppm");

        // 按一下复位键：从配置重新来一遍
        push(6);
        wait_done();
        board.U4.console.expect_text(name, 40.0e6);
        if (screen.losses != 1) $fatal(1, "FAIL  tb_board：显示器断过 %0d 次信号，应当只有按复位键的那一次", screen.losses);

        // 电脑那头运行 iceprog：把 1 号程序换掉，松开复位，机器自己起来，运行的应当是新的
        if ($value$plusargs("burn=%s", image)) begin
            board.U4.program_file(image, 24'h10_0000);
            wait_done();
            board.U4.console.expect_text(name, 40.0e6);
            screen.expect_text("score 0000", 60);
            screen.show();
        end
        if (image.len() == 0) $display("（没有写 +burn，所以没有试 USB 烧写）");
        $display("PASS  tb_board：%0t，每一只引脚都用到了：键盘、屏幕、灯、按键、声音、扩展口、两片存储器、存储卡、复位、USB", $realtime);
        $finish;
    end
    initial begin
        #(1_500_000_000.0);
        $fatal(1, "FAIL  tb_board：1.5 秒还没有完");
    end
endmodule
