// 由 KiCad 的网表自动生成（lib/net2sv.py），不要手改：g1.net，150 个器件，131 个网络。
`timescale 1ns / 1ps

module g1_board (
    .J1_GND(GND),          // GND
    .J1_VBUS(VBUS),        // VBUS
    .J1_CC1(n_J1_CC1),     // CC1
    .J1_DP(USB_DP),        // D+
    .J1_DM(USB_DM),        // D-
    J1_SBU1,               // SBU1
    .J1_CC2(n_J1_CC2),     // CC2
    J1_SBU2,               // SBU2
    .J1_SH(GND),           // SHIELD
    J2_1,
    J2_2,
    J2_3,
    J2_4,
    .J2_5(GND),
    .J2_6(GND),
    .J2_7(GND),
    .J2_8(GND),
    J2_9,
    .J2_10(GND),
    J2_11,
    J2_12,
    .J2_13(n_J2_Pad13),
    .J2_14(n_J2_Pad14),
    J2_15,
    .J2_SH(GND),
    .J3_1(n_J3_DATA),      // DATA
    J3_2,                  // NC2
    .J3_3(GND),            // GND
    .J3_4(P5V),            // VCC
    .J3_5(n_J3_CLK),       // CLK
    J3_6,                  // NC6
    .J3_SH(GND),           // SHIELD
    .J4_1(n_J4_DAT2),      // DAT2
    .J4_2(SD_CS_N),        // DAT3/CD
    .J4_3(SD_MOSI),        // CMD
    .J4_4(P3V3),           // VDD
    .J4_5(SD_SCK),         // CLK
    .J4_6(GND),            // VSS
    .J4_7(SD_MISO),        // DAT0
    .J4_8(n_J4_DAT1),      // DAT1
    J4_9,                  // DET_B
    J4_10,                 // DET_A
    .J4_SH(GND),           // SHIELD
    .J5_R1(n_C43_Pad2),
    .J5_R2(GND),
    .J5_S(GND),
    .J5_T(n_C43_Pad2),
    .J6_1(P3V3),           // Pin_1
    .J6_2(GND),            // Pin_2
    .J6_3(EXT0),           // Pin_3
    .J6_4(EXT1),           // Pin_4
    .J6_5(EXT2),           // Pin_5
    .J6_6(EXT3),           // Pin_6
    .J6_7(EXT4),           // Pin_7
    .J6_8(EXT5),           // Pin_8
    .J7_1(P3V3),           // Pin_1
    .J7_2(DONE),           // Pin_2
    .J7_3(FLASH_CS_N),     // Pin_3
    .J7_4(RST_N),          // Pin_4
    .J7_5(QSPI_IO0),       // Pin_5
    .J7_6(QSPI_SCK),       // Pin_6
    .J7_7(QSPI_IO1),       // Pin_7
    .J7_8(GND),            // Pin_8
    .J8_1(A_SCK),          // Pin_1
    .J8_2(EXT0),           // Pin_2
    .J8_3(A_MOSI),         // Pin_3
    .J8_4(EXT2),           // Pin_4
    .J8_5(A_MISO),         // Pin_5
    .J8_6(EXT3),           // Pin_6
    .J8_7(A_TMS),          // Pin_7
    .J8_8(EXT1)            // Pin_8
);
    inout wire P3V3, P5V, A_MISO, A_MOSI, A_SCK, A_TMS, DONE, EXT0;
    inout wire EXT1, EXT2, EXT3, EXT4, EXT5, FLASH_CS_N, QSPI_IO0, QSPI_IO1;
    inout wire QSPI_SCK, RST_N, SD_CS_N, SD_MISO, SD_MOSI, SD_SCK, USB_DM, USB_DP;
    inout wire VBUS, GND, n_C43_Pad2, n_J1_CC1, n_J1_CC2, n_J2_Pad13, n_J2_Pad14, n_J3_CLK;
    inout wire n_J3_DATA, n_J4_DAT1, n_J4_DAT2, J1_SBU1, J1_SBU2, J2_4, J2_9, J2_11;
    inout wire J2_12, J2_15, J3_2, J3_6, J4_9, J4_10;
    wire P1V2, P3V3_IN, P1V2_PLL, AUDIO, A_CS_N, BTN_A_N, BTN_DOWN_N, BTN_LEFT_N;
    wire BTN_RIGHT_N, BTN_UP_N, CLK25, LED_B_N, LED_G_N, LED_R_N, PS2_CLK, PS2_DAT;
    wire PSRAM_CS_N, QSPI_IO2, QSPI_IO3, SCK_U1, UART_RX, UART_TX, VCORE, VGA_B0;
    wire VGA_B1, VGA_BLUE, VGA_G0, VGA_G1, VGA_GREEN, VGA_HS, VGA_R0, VGA_R1;
    wire VGA_RED, VGA_VS, VPHY, VPLL, n_C42_Pad1, n_D1_BK, n_D1_GK, n_D1_RK;
    wire n_D2_A, n_D3_A, n_D3_K, n_Q3_G, n_U4_ADBUS2, n_U4_BDBUS0, n_U4_BDBUS1, n_U4_OSCI;
    wire n_U4_OSCO, n_U4_REF, n_U4_RESET, n_U8_CT, n_Y1_OUT;
    output real J2_1;
    output real J2_2;
    output real J2_3;

    capacitor C1 (.p1(VBUS), .p2(GND));    // 100n
    capacitor C2 (.p1(P5V), .p2(GND));    // 4.7u
    capacitor C3 (.p1(P1V2), .p2(GND));    // 4.7u
    capacitor C4 (.p1(P5V), .p2(GND));    // 1u
    capacitor C5 (.p1(P3V3_IN), .p2(GND));    // 1u
    capacitor C6 (.p1(P3V3_IN), .p2(n_U8_CT));    // 1n
    capacitor C7 (.p1(P3V3), .p2(GND));    // 10u
    capacitor C8 (.p1(P1V2_PLL), .p2(GND));    // 100n
    capacitor C9 (.p1(P1V2_PLL), .p2(GND));    // 4.7u
    capacitor C10 (.p1(P1V2), .p2(GND));    // 100n
    capacitor C11 (.p1(P1V2), .p2(GND));    // 100n
    capacitor C12 (.p1(P1V2), .p2(GND));    // 4.7u
    capacitor C13 (.p1(P3V3), .p2(GND));    // 100n
    capacitor C14 (.p1(P3V3), .p2(GND));    // 100n
    capacitor C15 (.p1(P3V3), .p2(GND));    // 100n
    capacitor C16 (.p1(P3V3), .p2(GND));    // 100n
    capacitor C17 (.p1(P3V3), .p2(GND));    // 4.7u
    capacitor C18 (.p1(P3V3), .p2(GND));    // 4.7u
    capacitor C19 (.p1(P3V3), .p2(GND));    // 100n
    capacitor C20 (.p1(P3V3), .p2(GND));    // 1u
    capacitor C21 (.p1(VCORE), .p2(GND));    // 4.7u
    capacitor C22 (.p1(VCORE), .p2(GND));    // 100n
    capacitor C23 (.p1(VCORE), .p2(GND));    // 100n
    capacitor C24 (.p1(VCORE), .p2(GND));    // 100n
    capacitor C25 (.p1(P3V3_IN), .p2(GND));    // 100n
    capacitor C26 (.p1(P3V3_IN), .p2(GND));    // 100n
    capacitor C27 (.p1(P3V3_IN), .p2(GND));    // 100n
    capacitor C28 (.p1(P3V3_IN), .p2(GND));    // 100n
    capacitor C29 (.p1(P3V3_IN), .p2(GND));    // 4.7u
    capacitor C30 (.p1(VPLL), .p2(GND));    // 4.7u
    capacitor C31 (.p1(VPLL), .p2(GND));    // 100n
    capacitor C32 (.p1(VPHY), .p2(GND));    // 4.7u
    capacitor C33 (.p1(GND), .p2(n_U4_OSCI));    // 33p
    capacitor C34 (.p1(GND), .p2(n_U4_OSCO));    // 33p
    capacitor C35 (.p1(VPHY), .p2(GND));    // 100n
    capacitor C36 (.p1(P3V3), .p2(GND));    // 100n
    capacitor C37 (.p1(P3V3), .p2(GND));    // 100n
    capacitor C38 (.p1(P3V3), .p2(GND));    // 100n
    capacitor C39 (.p1(P5V), .p2(GND));    // 100n
    capacitor C40 (.p1(P3V3), .p2(GND));    // 10u
    capacitor C41 (.p1(P3V3), .p2(GND));    // 100n
    capacitor C42 (.p1(n_C42_Pad1), .p2(GND));    // 47n
    coupling C43 (.p1(n_C42_Pad1), .p2(n_C43_Pad2));    // 10u
    capacitor C44 (.p1(BTN_UP_N), .p2(GND));    // 100n
    capacitor C45 (.p1(BTN_DOWN_N), .p2(GND));    // 100n
    capacitor C46 (.p1(BTN_LEFT_N), .p2(GND));    // 100n
    capacitor C47 (.p1(BTN_RIGHT_N), .p2(GND));    // 100n
    capacitor C48 (.p1(BTN_A_N), .p2(GND));    // 100n
    led_rgb D1 (.p1_blue_k(n_D1_BK), .p2_red_k(n_D1_RK), .p3_green_k(n_D1_GK), .p4_green_a(P3V3),
        .p5_red_a(P3V3), .p6_blue_a(P3V3));    // RGB
    led D2 (.p1(GND), .p2(n_D2_A));    // green
    led D3 (.p1(n_D3_K), .p2(n_D3_A));    // green
    resistor #(.OHMS(0)) F1 (.p1(VBUS), .p2(P5V));    // 0.75A
    resistor #(.OHMS(0)) FB1 (.p1(P3V3_IN), .p2(VPLL));    // 120R
    resistor #(.OHMS(0)) FB2 (.p1(P3V3_IN), .p2(VPHY));    // 120R
    bss138 Q1 (.p1_g(P3V3), .p2_s(PS2_CLK), .p3_d(n_J3_CLK));
    bss138 Q2 (.p1_g(P3V3), .p2_s(PS2_DAT), .p3_d(n_J3_DATA));
    bss138 Q3 (.p1_g(n_Q3_G), .p2_s(GND), .p3_d(n_D3_K));
    pull #(.OHMS(5100), .RAIL(2)) R1 (.p1(n_J1_CC1), .p2(GND));    // 5.1k
    pull #(.OHMS(5100), .RAIL(2)) R2 (.p1(n_J1_CC2), .p2(GND));    // 5.1k
    pull #(.OHMS(1000), .RAIL(1)) R3 (.p1(P3V3), .p2(n_D2_A));    // 1k
    resistor #(.OHMS(100)) R4 (.p1(P1V2_PLL), .p2(P1V2));    // 100
    pull #(.OHMS(10000), .RAIL(1)) R5 (.p1(P3V3), .p2(FLASH_CS_N));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R6 (.p1(P3V3), .p2(PSRAM_CS_N));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R7 (.p1(P3V3), .p2(QSPI_SCK));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R8 (.p1(P3V3), .p2(QSPI_IO2));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R9 (.p1(P3V3), .p2(QSPI_IO3));    // 10k
    pull #(.OHMS(12000), .RAIL(2)) R10 (.p1(n_U4_REF), .p2(GND));    // 12k 1%
    pull #(.OHMS(1000), .RAIL(1)) R11 (.p1(P3V3_IN), .p2(n_U4_RESET));    // 1k
    resistor #(.OHMS(1000)) R12 (.p1(n_U4_BDBUS1), .p2(UART_TX));    // 1k
    resistor #(.OHMS(1000)) R13 (.p1(n_U4_ADBUS2), .p2(A_MISO));    // 1k
    pull #(.OHMS(10000), .RAIL(1)) R14 (.p1(P3V3_IN), .p2(A_CS_N));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R15 (.p1(P3V3), .p2(UART_RX));    // 10k
    resistor #(.OHMS(1000)) R16 (.p1(n_U4_BDBUS0), .p2(UART_RX));    // 1k
    resistor #(.OHMS(33)) R17 (.p1(n_Y1_OUT), .p2(CLK25));    // 33
    pull #(.OHMS(10000), .RAIL(1)) R18 (.p1(P3V3), .p2(RST_N));    // 10k
    pull #(.OHMS(2200), .RAIL(1)) R19 (.p1(P3V3), .p2(DONE));    // 2.2k
    resistor #(.OHMS(10000)) R20 (.p1(DONE), .p2(n_Q3_G));    // 10k
    pull #(.OHMS(1000), .RAIL(1)) R21 (.p1(P3V3), .p2(n_D3_A));    // 1k
    resistor #(.OHMS(100)) R28 (.p1(n_J2_Pad13), .p2(VGA_HS));    // 100
    resistor #(.OHMS(100)) R29 (.p1(n_J2_Pad14), .p2(VGA_VS));    // 100
    pull #(.OHMS(10000), .RAIL(1)) R30 (.p1(P3V3), .p2(PS2_CLK));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R31 (.p1(P3V3), .p2(PS2_DAT));    // 10k
    pull #(.OHMS(4700), .RAIL(1)) R32 (.p1(P5V), .p2(n_J3_CLK));    // 4.7k
    pull #(.OHMS(4700), .RAIL(1)) R33 (.p1(P5V), .p2(n_J3_DATA));    // 4.7k
    pull #(.OHMS(10000), .RAIL(1)) R34 (.p1(P3V3), .p2(n_J4_DAT2));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R35 (.p1(P3V3), .p2(SD_CS_N));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R36 (.p1(P3V3), .p2(SD_MOSI));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R37 (.p1(P3V3), .p2(SD_MISO));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R38 (.p1(P3V3), .p2(n_J4_DAT1));    // 10k
    resistor #(.OHMS(470)) R39 (.p1(AUDIO), .p2(n_C42_Pad1));    // 470
    pull #(.OHMS(220), .RAIL(2)) R40 (.p1(n_C42_Pad1), .p2(GND));    // 220
    pull #(.OHMS(10000), .RAIL(2)) R41 (.p1(n_C43_Pad2), .p2(GND));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R42 (.p1(P3V3), .p2(BTN_UP_N));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R43 (.p1(P3V3), .p2(BTN_DOWN_N));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R44 (.p1(P3V3), .p2(BTN_LEFT_N));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R45 (.p1(P3V3), .p2(BTN_RIGHT_N));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R46 (.p1(P3V3), .p2(BTN_A_N));    // 10k
    resistor #(.OHMS(100)) R47 (.p1(LED_B_N), .p2(n_D1_BK));    // 100
    resistor #(.OHMS(470)) R48 (.p1(LED_R_N), .p2(n_D1_RK));    // 470
    resistor #(.OHMS(100)) R49 (.p1(LED_G_N), .p2(n_D1_GK));    // 100
    resistor #(.OHMS(10)) R50 (.p1(SCK_U1), .p2(QSPI_SCK));    // 10
    button SW1 (.p1(GND), .p2(BTN_UP_N));    // 上
    button SW2 (.p1(GND), .p2(BTN_DOWN_N));    // 下
    button SW3 (.p1(GND), .p2(BTN_LEFT_N));    // 左
    button SW4 (.p1(GND), .p2(BTN_RIGHT_N));    // 右
    button SW5 (.p1(GND), .p2(BTN_A_N));    // A
    button SW6 (.p1(GND), .p2(RST_N));    // RESET
    ice40up5k_sg48 U1 (.p1_vccio_2(P3V3), .p2_iob_6a(BTN_UP_N), .p3_iob_9b(BTN_DOWN_N),
        .p4_iob_8a(BTN_LEFT_N), .p5_vcc(P1V2), .p6_iob_13b(UART_RX), .p7_cdone(DONE),
        .p8_creset_b(RST_N), .p9_iob_16a(UART_TX), .p10_iob_18a(BTN_RIGHT_N),
        .p11_iob_20a(BTN_A_N), .p12_iob_22a(QSPI_IO2), .p13_iob_24a(QSPI_IO3),
        .p14_iob_32a_spi_so(QSPI_IO0), .p15_iob_34a_spi_sck(SCK_U1),
        .p16_iob_35b_spi_ss(FLASH_CS_N), .p17_iob_33b_spi_si(QSPI_IO1), .p18_iob_31b(PSRAM_CS_N),
        .p19_iob_29b(SD_CS_N), .p20_iob_25b_g3(SD_SCK), .p21_iob_23b(SD_MOSI),
        .p22_spi_vccio1(P3V3), .p23_iot_37a(SD_MISO), .p24_vpp_2v5(P3V3), .p25_iot_36b(PS2_CLK),
        .p26_iot_39a(PS2_DAT), .p27_iot_38b(AUDIO), .p28_iot_41a(EXT0), .p29_vccpll(P1V2_PLL),
        .p30_vcc(P1V2), .p31_iot_42b(EXT1), .p32_iot_43a(EXT2), .p33_vccio_0(P3V3),
        .p34_iot_44b(EXT3), .p35_iot_46b_g0(CLK25), .p36_iot_48b(EXT4), .p37_iot_45a_g1(EXT5),
        .p38_iot_50b(VGA_VS), .p39_rgb0(LED_R_N), .p40_rgb1(LED_G_N), .p41_rgb2(LED_B_N),
        .p42_iot_51a(VGA_HS), .p43_iot_49a(VGA_B0), .p44_iob_3b_g6(VGA_B1), .p45_iob_5b(VGA_G0),
        .p46_iob_0a(VGA_G1), .p47_iob_2a(VGA_R0), .p48_iob_4a(VGA_R1), .p49_gnd(GND));
    flash_w25q128 U2 (.p1_cs_n(FLASH_CS_N), .p2_do_io1(QSPI_IO1), .p3_wp_n_io2(QSPI_IO2),
        .p4_gnd(GND), .p5_di_io0(QSPI_IO0), .p6_clk(QSPI_SCK), .p7_hold_n_io3(QSPI_IO3),
        .p8_vcc(P3V3));
    psram_aps6404l U3 (.p1_ce_n(PSRAM_CS_N), .p2_so_sio1(QSPI_IO1), .p3_sio2(QSPI_IO2),
        .p4_vss(GND), .p5_si_sio0(QSPI_IO0), .p6_clk(QSPI_SCK), .p7_sio3(QSPI_IO3), .p8_vdd(P3V3));
    ft2232hl U4 (.p1_gnd(GND), .p2_osci(n_U4_OSCI), .p3_osco(n_U4_OSCO), .p4_vphy(VPHY),
        .p5_gnd(GND), .p6_ref(n_U4_REF), .p7_dm(USB_DM), .p8_dp(USB_DP), .p9_vpll(VPLL),
        .p10_agnd(GND), .p11_gnd(GND), .p12_vcore(VCORE), .p13_test(GND), .p14_reset_n(n_U4_RESET),
        .p15_gnd(GND), .p16_adbus0(A_SCK), .p17_adbus1(A_MOSI), .p18_adbus2(n_U4_ADBUS2),
        .p19_adbus3(A_TMS), .p20_vccio(P3V3_IN), .p21_adbus4(A_CS_N), .p22_adbus5(),
        .p23_adbus6(DONE), .p24_adbus7(RST_N), .p25_gnd(GND), .p26_acbus0(), .p27_acbus1(),
        .p28_acbus2(), .p29_acbus3(), .p30_acbus4(), .p31_vccio(P3V3_IN), .p32_acbus5(),
        .p33_acbus6(), .p34_acbus7(), .p35_gnd(GND), .p36_suspend_n(), .p37_vcore(VCORE),
        .p38_bdbus0(n_U4_BDBUS0), .p39_bdbus1(n_U4_BDBUS1), .p40_bdbus2(), .p41_bdbus3(),
        .p42_vccio(P3V3_IN), .p43_bdbus4(), .p44_bdbus5(), .p45_bdbus6(), .p46_bdbus7(),
        .p47_gnd(GND), .p48_bcbus0(), .p49_vregout(VCORE), .p50_vregin(P3V3_IN), .p51_gnd(GND),
        .p52_bcbus1(), .p53_bcbus2(), .p54_bcbus3(), .p55_bcbus4(), .p56_vccio(P3V3_IN),
        .p57_bcbus5(), .p58_bcbus6(), .p59_bcbus7(), .p60_pwren_n(), .p61_eedata(), .p62_eeclk(),
        .p63_eecs(), .p64_vcore(VCORE));
    tlv75533 U5 (.p1_out(P3V3_IN), .p2_nc(), .p3_gnd(GND), .p4_en(P5V), .p5_nc(), .p6_in(P5V),
        .p7_pad(GND));
    tlv75712 U6 (.p1_in(P5V), .p2_gnd(GND), .p3_en(P5V), .p4_nc(), .p5_out(P1V2));
    reset_apx803s U7 (.p1_gnd(GND), .p2_reset_n(RST_N), .p3_vcc(P3V3));
    tps22917 U8 (.p1_vin(P3V3_IN), .p2_gnd(GND), .p3_on(P1V2), .p4_ct(n_U8_CT), .p5_qod(),
        .p6_vout(P3V3));
    sn74lvc125 U9 (.p1_1oe_n(RST_N), .p2_1a(A_SCK), .p3_1y(QSPI_SCK), .p4_2oe_n(RST_N),
        .p5_2a(A_MOSI), .p6_2y(QSPI_IO0), .p7_gnd(GND), .p8_3y(FLASH_CS_N), .p9_3a(A_CS_N),
        .p10_3oe_n(RST_N), .p11_4y(A_MISO), .p12_4a(QSPI_IO1), .p13_4oe_n(RST_N), .p14_vcc(P3V3));
    usblc6 U10 (.p1_io1(USB_DM), .p2_gnd(GND), .p3_io2(USB_DP), .p4_io2(USB_DP), .p5_vbus(VBUS),
        .p6_io1(USB_DM));
    osc_25mhz Y1 (.p1_enable(P3V3), .p2_gnd(GND), .p3_out(n_Y1_OUT), .p4_vdd(P3V3));
    crystal Y2 (.p1(n_U4_OSCI), .p2_gnd(GND), .p3(n_U4_OSCO), .p4_gnd(GND));
    vga_level #(.OHMS_HI(390), .OHMS_LO(820)) RED (.hi(VGA_R1), .lo(VGA_R0), .volts(J2_1));
    vga_level #(.OHMS_HI(390), .OHMS_LO(820)) GREEN (.hi(VGA_G1), .lo(VGA_G0), .volts(J2_2));
    vga_level #(.OHMS_HI(390), .OHMS_LO(820)) BLUE (.hi(VGA_B1), .lo(VGA_B0), .volts(J2_3));
endmodule
