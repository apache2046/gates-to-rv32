// 由 KiCad 的网表自动生成（lib/net2sv.py），不要手改：count4.net，20 个器件，16 个网络。
`timescale 1ns / 1ps

module count4 (
    .J1_1(P3V3),        // Pin_1
    .J1_2(GND)          // Pin_2
);
    inout wire P3V3, GND;
    wire CLK, CLR_N, Q0, Q1, Q2, Q3, n_C1_Pad1, n_D1_A;
    wire n_D2_A, n_D3_A, n_D4_A, n_R1_Pad2;

    capacitor C1 (.p1(n_C1_Pad1), .p2(GND));    // 100n
    capacitor C2 (.p1(P3V3), .p2(GND));    // 10u
    capacitor C3 (.p1(P3V3), .p2(GND));    // 100n
    capacitor C4 (.p1(P3V3), .p2(GND));    // 100n
    led D1 (.p1(GND), .p2(n_D1_A));    // green
    led D2 (.p1(GND), .p2(n_D2_A));    // green
    led D3 (.p1(GND), .p2(n_D3_A));    // green
    led D4 (.p1(GND), .p2(n_D4_A));    // green
    pull #(.OHMS(10000), .RAIL(1)) R1 (.p1(P3V3), .p2(n_R1_Pad2));    // 10k
    resistor #(.OHMS(1000)) R2 (.p1(n_R1_Pad2), .p2(n_C1_Pad1));    // 1k
    pull #(.OHMS(10000), .RAIL(1)) R3 (.p1(P3V3), .p2(CLR_N));    // 10k
    resistor #(.OHMS(330)) R4 (.p1(Q0), .p2(n_D1_A));    // 330
    resistor #(.OHMS(330)) R5 (.p1(Q1), .p2(n_D2_A));    // 330
    resistor #(.OHMS(330)) R6 (.p1(Q2), .p2(n_D3_A));    // 330
    resistor #(.OHMS(330)) R7 (.p1(Q3), .p2(n_D4_A));    // 330
    button SW1 (.p1(GND), .p2(n_R1_Pad2));    // COUNT
    button SW2 (.p1(GND), .p2(CLR_N));    // CLEAR
    ic_74LVC1G17 U1 (.p1(), .p2(n_C1_Pad1), .p3(GND), .p4(CLK), .p5(P3V3));
    ic_74HC163 U2 (.p1(CLR_N), .p2(CLK), .p3(GND), .p4(GND), .p5(GND), .p6(GND), .p7(P3V3),
        .p8(GND), .p9(P3V3), .p10(P3V3), .p11(Q3), .p12(Q2), .p13(Q1), .p14(Q0), .p15(),
        .p16(P3V3));
endmodule
