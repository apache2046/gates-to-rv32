// 由 KiCad 的网表自动生成（lib/net2sv.py），不要手改：core.net，49 个器件，59 个网络。
`timescale 1ns / 1ps

module core (
    .J1_1(P5V),          // Pin_1
    .J1_2(GND),          // Pin_2
    .J2_1(GND),          // Pin_1
    .J2_2(P3V3),         // Pin_2
    .J2_3(VGA_R1),       // Pin_3
    .J2_4(VGA_R0),       // Pin_4
    .J2_5(VGA_G1),       // Pin_5
    .J2_6(VGA_G0),       // Pin_6
    .J2_7(VGA_B1),       // Pin_7
    .J2_8(VGA_B0),       // Pin_8
    .J2_9(VGA_HS),       // Pin_9
    .J2_10(VGA_VS),      // Pin_10
    .J2_11(EXT5),        // Pin_11
    .J2_12(EXT4),        // Pin_12
    .J2_13(EXT3),        // Pin_13
    .J2_14(EXT2),        // Pin_14
    .J2_15(EXT1),        // Pin_15
    .J2_16(EXT0),        // Pin_16
    .J2_17(PS2_DAT),     // Pin_17
    .J2_18(AUDIO),       // Pin_18
    .J2_19(SD_MISO),     // Pin_19
    .J2_20(PS2_CLK),     // Pin_20
    .J2_21(SD_MOSI),     // Pin_21
    .J2_22(SD_SCK),      // Pin_22
    .J2_23(GND),         // Pin_23
    .J2_24(SD_CS_N),     // Pin_24
    .J2_25(UART_TX),     // Pin_25
    .J2_26(UART_RX),     // Pin_26
    .J2_27(BTN_A_N),     // Pin_27
    .J2_28(BTN_RIGHT_N),  // Pin_28
    .J2_29(BTN_LEFT_N),  // Pin_29
    .J2_30(BTN_DOWN_N),  // Pin_30
    .J2_31(BTN_UP_N),    // Pin_31
    .J2_32(GND),         // Pin_32
    .J3_1(P3V3),         // Pin_1
    .J3_2(DONE),         // Pin_2
    .J3_3(FLASH_CS_N),   // Pin_3
    .J3_4(RST_N),        // Pin_4
    .J3_5(QSPI_IO0),     // Pin_5
    .J3_6(QSPI_SCK),     // Pin_6
    .J3_7(QSPI_IO1),     // Pin_7
    .J3_8(GND)           // Pin_8
);
    inout wire P3V3, P5V, AUDIO, BTN_A_N, BTN_DOWN_N, BTN_LEFT_N, BTN_RIGHT_N, BTN_UP_N;
    inout wire DONE, EXT0, EXT1, EXT2, EXT3, EXT4, EXT5, FLASH_CS_N;
    inout wire PS2_CLK, PS2_DAT, QSPI_IO0, QSPI_IO1, QSPI_SCK, RST_N, SD_CS_N, SD_MISO;
    inout wire SD_MOSI, SD_SCK, UART_RX, UART_TX, VGA_B0, VGA_B1, VGA_G0, VGA_G1;
    inout wire VGA_HS, VGA_R0, VGA_R1, VGA_VS, GND;
    wire P1V2, P1V2_PLL, P3V3_IN, CLK25, LED_B_N, LED_G_N, LED_R_N, PSRAM_CS_N;
    wire QSPI_IO2, QSPI_IO3, n_D1_BK, n_D1_GK, n_D1_RK, n_D2_A, n_D2_K, n_Q1_G;
    wire n_U8_CT, n_Y1_OUT;

    capacitor C1 (.p1(P5V), .p2(GND));    // 4.7u
    capacitor C2 (.p1(P1V2), .p2(GND));    // 4.7u
    capacitor C3 (.p1(P5V), .p2(GND));    // 1u
    capacitor C4 (.p1(P3V3), .p2(GND));    // 10u
    capacitor C5 (.p1(P1V2_PLL), .p2(GND));    // 100n
    capacitor C6 (.p1(P1V2_PLL), .p2(GND));    // 4.7u
    capacitor C7 (.p1(P1V2), .p2(GND));    // 100n
    capacitor C8 (.p1(P1V2), .p2(GND));    // 100n
    capacitor C9 (.p1(P1V2), .p2(GND));    // 4.7u
    capacitor C10 (.p1(P3V3), .p2(GND));    // 100n
    capacitor C11 (.p1(P3V3), .p2(GND));    // 100n
    capacitor C12 (.p1(P3V3), .p2(GND));    // 100n
    capacitor C13 (.p1(P3V3), .p2(GND));    // 100n
    capacitor C14 (.p1(P3V3), .p2(GND));    // 4.7u
    capacitor C15 (.p1(P3V3), .p2(GND));    // 4.7u
    capacitor C16 (.p1(P3V3), .p2(GND));    // 100n
    capacitor C17 (.p1(P3V3), .p2(GND));    // 100n
    capacitor C18 (.p1(P3V3), .p2(GND));    // 100n
    capacitor C19 (.p1(P3V3_IN), .p2(GND));    // 1u
    capacitor C20 (.p1(P3V3_IN), .p2(n_U8_CT));    // 1n
    led_rgb D1 (.p1(n_D1_RK), .p2(n_D1_GK), .p3(n_D1_BK), .p4(P3V3));    // RGB
    led D2 (.p1(n_D2_K), .p2(n_D2_A));    // green
    ic_BSS138 Q1 (.p1(n_Q1_G), .p2(GND), .p3(n_D2_K));
    resistor #(.OHMS(100)) R1 (.p1(P1V2_PLL), .p2(P1V2));    // 100
    pull #(.OHMS(10000), .RAIL(1)) R2 (.p1(P3V3), .p2(FLASH_CS_N));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R3 (.p1(P3V3), .p2(PSRAM_CS_N));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R4 (.p1(P3V3), .p2(QSPI_SCK));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R5 (.p1(P3V3), .p2(QSPI_IO2));    // 10k
    pull #(.OHMS(10000), .RAIL(1)) R6 (.p1(P3V3), .p2(QSPI_IO3));    // 10k
    resistor #(.OHMS(33)) R7 (.p1(n_Y1_OUT), .p2(CLK25));    // 33
    pull #(.OHMS(10000), .RAIL(1)) R8 (.p1(P3V3), .p2(RST_N));    // 10k
    resistor #(.OHMS(470)) R9 (.p1(LED_R_N), .p2(n_D1_RK));    // 470
    resistor #(.OHMS(100)) R10 (.p1(LED_G_N), .p2(n_D1_GK));    // 100
    resistor #(.OHMS(100)) R11 (.p1(LED_B_N), .p2(n_D1_BK));    // 100
    pull #(.OHMS(1000), .RAIL(1)) R12 (.p1(P3V3), .p2(n_D2_A));    // 1k
    pull #(.OHMS(2200), .RAIL(1)) R13 (.p1(P3V3), .p2(DONE));    // 2.2k
    resistor #(.OHMS(10000)) R14 (.p1(DONE), .p2(n_Q1_G));    // 10k
    button SW1 (.p1(GND), .p2(RST_N));    // RESET
    ic_ICE40UP5K_SG48I U1 (.p1(P3V3), .p2(BTN_UP_N), .p3(BTN_DOWN_N), .p4(BTN_LEFT_N), .p5(P1V2),
        .p6(UART_RX), .p7(DONE), .p8(RST_N), .p9(UART_TX), .p10(BTN_RIGHT_N), .p11(BTN_A_N),
        .p12(QSPI_IO2), .p13(QSPI_IO3), .p14(QSPI_IO0), .p15(QSPI_SCK), .p16(FLASH_CS_N),
        .p17(QSPI_IO1), .p18(PSRAM_CS_N), .p19(SD_CS_N), .p20(SD_SCK), .p21(SD_MOSI), .p22(P3V3),
        .p23(SD_MISO), .p24(P3V3), .p25(PS2_CLK), .p26(PS2_DAT), .p27(AUDIO), .p28(EXT0),
        .p29(P1V2_PLL), .p30(P1V2), .p31(EXT1), .p32(EXT2), .p33(P3V3), .p34(EXT3), .p35(CLK25),
        .p36(EXT4), .p37(EXT5), .p38(VGA_VS), .p39(LED_R_N), .p40(LED_G_N), .p41(LED_B_N),
        .p42(VGA_HS), .p43(VGA_B0), .p44(VGA_B1), .p45(VGA_G0), .p46(VGA_G1), .p47(VGA_R0),
        .p48(VGA_R1), .p49(GND));
    ic_W25Q128JVSIQ U2 (.p1(FLASH_CS_N), .p2(QSPI_IO1), .p3(QSPI_IO2), .p4(GND), .p5(QSPI_IO0),
        .p6(QSPI_SCK), .p7(QSPI_IO3), .p8(P3V3));
    ic_APS6404L_3SQR_SN U3 (.p1(PSRAM_CS_N), .p2(QSPI_IO1), .p3(QSPI_IO2), .p4(GND), .p5(QSPI_IO0),
        .p6(QSPI_SCK), .p7(QSPI_IO3), .p8(P3V3));
    ic_TLV75533PDRV U5 (.p1(P3V3_IN), .p2(), .p3(GND), .p4(P5V), .p5(), .p6(P5V), .p7(GND));
    ic_TLV75712PDBV U6 (.p1(P5V), .p2(GND), .p3(P5V), .p4(), .p5(P1V2));
    ic_APX803S_29SA U7 (.p1(GND), .p2(RST_N), .p3(P3V3));
    ic_TPS22917DBV U8 (.p1(P3V3_IN), .p2(GND), .p3(P1V2), .p4(n_U8_CT), .p5(), .p6(P3V3));
    ic_25MHz Y1 (.p1(P3V3), .p2(GND), .p3(n_Y1_OUT), .p4(P3V3));
endmodule
