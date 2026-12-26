// 小电脑 G1 的板子，手工接的一份。真的那一份由 KiCad 的网表生成，模块名、插座的端口、器件的位号都一样，拿来换掉这个文件，
// tb_board.sv 一个字不改就能跑。这里没有的是电阻的阻值、电容和电源芯片：上拉写成 pullup，电源按次序一样一样地升起来。
//
// 端口：插座的每只脚一个，J3_5 是 J3 的 5 号脚。J2（VGA）的三根颜色线是电压，类型是 real。
`timescale 1ns/1ps
module g1_board (
    inout  wire J1_VBUS, inout wire J1_GND, inout wire J1_DP, inout wire J1_DM,                    // USB-C
    output real J2_1, output real J2_2, output real J2_3, inout wire J2_5, inout wire J2_6, inout wire J2_7,
    inout  wire J2_8, inout wire J2_10, inout wire J2_13, inout wire J2_14,                        // VGA
    inout  wire J3_1, inout wire J3_3, inout wire J3_4, inout wire J3_5,                           // 键盘
    inout  wire J4_1, inout wire J4_2, inout wire J4_3, inout wire J4_4, inout wire J4_5, inout wire J4_6,
    inout  wire J4_7, inout wire J4_8,                                                             // 存储卡
    inout  wire J5_T,                                                                              // 声音
    inout  wire J6_1, inout wire J6_2, inout wire J6_3, inout wire J6_4, inout wire J6_5, inout wire J6_6,
    inout  wire J6_7, inout wire J6_8                                                              // 扩展口
);
    // ── 电源 ── 5 V 来了以后，桥马上有 3.3 V；其余的先 1.2 V，再 3.3 V
    wire  GND = J1_GND;
    logic P3V3_USB = 1'b0, P1V2 = 1'b0, P3V3 = 1'b0;
    always @(J1_VBUS)
        if (J1_VBUS === 1'b1) begin
            #(50_000.0)  P3V3_USB = 1'b1;
            #(50_000.0)  P1V2     = 1'b1;
            #(100_000.0) P3V3     = 1'b1;
        end

    // ── 线 ── 名字和 pins.csv 里的一样
    wire RST_N, DONE, CLK25, UART_RX, UART_TX, QSPI_SCK, FLASH_CS_N, PSRAM_CS_N, QSPI_IO0, QSPI_IO1, QSPI_IO2, QSPI_IO3;
    wire SD_CS_N, SD_SCK, SD_MOSI, SD_MISO, PS2_CLK, PS2_DAT, AUDIO, EXT0, EXT1, EXT2, EXT3, EXT4, EXT5;
    wire LED_R_N, LED_G_N, LED_B_N, VGA_HS, VGA_VS, VGA_R0, VGA_R1, VGA_G0, VGA_G1, VGA_B0, VGA_B1;
    wire BTN_UP_N, BTN_DOWN_N, BTN_LEFT_N, BTN_RIGHT_N, BTN_A_N;
    wire A_SCK, A_MOSI, A_MISO, A_CS_N, VCORE;   // 桥的烧写口，和它自己的 1.8 V

    // 上拉电阻：表里“pull = up”的那些线，另外还有键盘的 5 V 那一边、桥的片选
    pullup (RST_N);      pullup (DONE);       pullup (QSPI_IO2);    pullup (QSPI_IO3);    pullup (QSPI_SCK);
    pullup (FLASH_CS_N); pullup (PSRAM_CS_N); pullup (SD_CS_N);     pullup (SD_MOSI);     pullup (SD_MISO);
    pullup (PS2_CLK);    pullup (PS2_DAT);    pullup (J3_5);        pullup (J3_1);        pullup (A_CS_N);
    pullup (BTN_UP_N);   pullup (BTN_DOWN_N); pullup (BTN_LEFT_N);  pullup (BTN_RIGHT_N); pullup (BTN_A_N);

    // ── 器件 ──
    ice40up5k_sg48 U1 (
        .p1_vccio_2(P3V3), .p2_iob_6a(BTN_UP_N), .p3_iob_9b(BTN_DOWN_N), .p4_iob_8a(BTN_LEFT_N), .p5_vcc(P1V2),
        .p6_iob_13b(UART_RX), .p7_cdone(DONE), .p8_creset_b(RST_N), .p9_iob_16a(UART_TX), .p10_iob_18a(BTN_RIGHT_N),
        .p11_iob_20a(BTN_A_N), .p12_iob_22a(QSPI_IO2), .p13_iob_24a(QSPI_IO3), .p14_iob_32a_spi_so(QSPI_IO0),
        .p15_iob_34a_spi_sck(QSPI_SCK), .p16_iob_35b_spi_ss(FLASH_CS_N), .p17_iob_33b_spi_si(QSPI_IO1),
        .p18_iob_31b(PSRAM_CS_N), .p19_iob_29b(SD_CS_N), .p20_iob_25b_g3(SD_SCK), .p21_iob_23b(SD_MOSI),
        .p22_spi_vccio1(P3V3), .p23_iot_37a(SD_MISO), .p24_vpp_2v5(P3V3), .p25_iot_36b(PS2_CLK), .p26_iot_39a(PS2_DAT),
        .p27_iot_38b(AUDIO), .p28_iot_41a(EXT0), .p29_vccpll(P1V2), .p30_vcc(P1V2), .p31_iot_42b(EXT1),
        .p32_iot_43a(EXT2), .p33_vccio_0(P3V3), .p34_iot_44b(EXT3), .p35_iot_46b_g0(CLK25), .p36_iot_48b(EXT4),
        .p37_iot_45a_g1(EXT5), .p38_iot_50b(VGA_VS), .p39_rgb0(LED_R_N), .p40_rgb1(LED_G_N), .p41_rgb2(LED_B_N),
        .p42_iot_51a(VGA_HS), .p43_iot_49a(VGA_B0), .p44_iob_3b_g6(VGA_B1), .p45_iob_5b(VGA_G0), .p46_iob_0a(VGA_G1),
        .p47_iob_2a(VGA_R0), .p48_iob_4a(VGA_R1), .p49_gnd(GND)
    );
    flash_w25q128 U2 (
        .p1_cs_n(FLASH_CS_N), .p2_do_io1(QSPI_IO1), .p3_wp_n_io2(QSPI_IO2), .p4_gnd(GND),
        .p5_di_io0(QSPI_IO0), .p6_clk(QSPI_SCK), .p7_hold_n_io3(QSPI_IO3), .p8_vcc(P3V3)
    );
    psram_aps6404l U3 (
        .p1_ce_n(PSRAM_CS_N), .p2_so_sio1(QSPI_IO1), .p3_sio2(QSPI_IO2), .p4_vss(GND),
        .p5_si_sio0(QSPI_IO0), .p6_clk(QSPI_SCK), .p7_sio3(QSPI_IO3), .p8_vdd(P3V3)
    );
    osc_25mhz     Y1 (.p1_enable(P3V3), .p2_gnd(GND), .p3_out(CLK25), .p4_vdd(P3V3));
    reset_apx803s U7 (.p1_gnd(GND), .p2_reset_n(RST_N), .p3_vcc(P3V3));
    // 桥：通道 B 是控制台；通道 A 隔着 U9 到 flash，只有复位的时候接通
    ft2232hl U4 (
        .p1_gnd(GND), .p2_osci(1'b0), .p3_osco(), .p4_vphy(P3V3_USB), .p5_gnd(GND), .p6_ref(), .p7_dm(J1_DM), .p8_dp(J1_DP),
        .p9_vpll(P3V3_USB), .p10_agnd(GND), .p11_gnd(GND), .p12_vcore(VCORE), .p13_test(GND), .p14_reset_n(P3V3_USB),
        .p15_gnd(GND), .p16_adbus0(A_SCK), .p17_adbus1(A_MOSI), .p18_adbus2(A_MISO), .p19_adbus3(), .p20_vccio(P3V3_USB),
        .p21_adbus4(A_CS_N), .p22_adbus5(), .p23_adbus6(DONE), .p24_adbus7(RST_N), .p25_gnd(GND), .p26_acbus0(),
        .p27_acbus1(), .p28_acbus2(), .p29_acbus3(), .p30_acbus4(), .p31_vccio(P3V3_USB), .p32_acbus5(), .p33_acbus6(),
        .p34_acbus7(), .p35_gnd(GND), .p36_suspend_n(), .p37_vcore(VCORE), .p38_bdbus0(UART_RX), .p39_bdbus1(UART_TX),
        .p40_bdbus2(), .p41_bdbus3(), .p42_vccio(P3V3_USB), .p43_bdbus4(), .p44_bdbus5(), .p45_bdbus6(), .p46_bdbus7(),
        .p47_gnd(GND), .p48_bcbus0(), .p49_vregout(VCORE), .p50_vregin(P3V3_USB), .p51_gnd(GND), .p52_bcbus1(),
        .p53_bcbus2(), .p54_bcbus3(), .p55_bcbus4(), .p56_vccio(P3V3_USB), .p57_bcbus5(), .p58_bcbus6(), .p59_bcbus7(),
        .p60_pwren_n(), .p61_eedata(), .p62_eeclk(), .p63_eecs(), .p64_vcore(VCORE)
    );
    sn74lvc125 U9 (
        .p1_1oe_n(RST_N), .p2_1a(A_SCK), .p3_1y(QSPI_SCK), .p4_2oe_n(RST_N), .p5_2a(A_MOSI), .p6_2y(QSPI_IO0), .p7_gnd(GND),
        .p8_3y(FLASH_CS_N), .p9_3a(A_CS_N), .p10_3oe_n(RST_N), .p11_4y(A_MISO), .p12_4a(QSPI_IO1), .p13_4oe_n(RST_N), .p14_vcc(P3V3)
    );
    bss138    Q1  (.p1_g(P3V3), .p2_s(PS2_CLK), .p3_d(J3_5));
    bss138    Q2  (.p1_g(P3V3), .p2_s(PS2_DAT), .p3_d(J3_1));
    led_rgb   D1  (.p1_blue_k(LED_B_N), .p2_red_k(LED_R_N), .p3_green_k(LED_G_N), .p4_green_a(P3V3), .p5_red_a(P3V3), .p6_blue_a(P3V3));
    vga_level RED (.hi(VGA_R1), .lo(VGA_R0), .volts(J2_1)), GREEN (.hi(VGA_G1), .lo(VGA_G0), .volts(J2_2)),
              BLUE (.hi(VGA_B1), .lo(VGA_B0), .volts(J2_3));
    button    SW1 (.p1(BTN_UP_N), .p2(GND)), SW2 (.p1(BTN_DOWN_N), .p2(GND)), SW3 (.p1(BTN_LEFT_N), .p2(GND)),
              SW4 (.p1(BTN_RIGHT_N), .p2(GND)), SW5 (.p1(BTN_A_N), .p2(GND)), SW6 (.p1(RST_N), .p2(GND));

    // ── 插座 ──
    assign {J2_5, J2_6, J2_7, J2_8, J2_10, J3_3, J4_6, J6_2} = {8{GND}};
    assign {J4_4, J6_1} = {2{P3V3}};
    assign J3_4 = J1_VBUS;
    tran (J2_13, VGA_HS);
    tran (J2_14, VGA_VS);
    tran (J4_2, SD_CS_N);
    tran (J4_3, SD_MOSI);
    tran (J4_5, SD_SCK);
    tran (J4_7, SD_MISO);
    tran (J5_T, AUDIO);
    tran (J6_3, EXT0);
    tran (J6_4, EXT1);
    tran (J6_5, EXT2);
    tran (J6_6, EXT3);
    tran (J6_7, EXT4);
    tran (J6_8, EXT5);
endmodule

// 按键：测试台写 pressed
module button (
    inout wire p1,
    inout wire p2
);
    logic pressed = 1'b0;
    tranif1 contact (p1, p2, pressed);
endmodule
