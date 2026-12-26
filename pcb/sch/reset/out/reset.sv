// 由 KiCad 的网表自动生成（lib/net2sv.py），不要手改：reset.net，7 个器件，4 个网络。
`timescale 1ns / 1ps

module reset (
    .J1_1(P3V3),        // Pin_1
    .J1_2(GND),         // Pin_2
    .J1_3(RST_N)        // Pin_3
);
    inout wire P3V3, RST_N, GND;
    wire n_D1_A;

    capacitor C1 (.p1(P3V3), .p2(GND));    // 100n
    led D1 (.p1(RST_N), .p2(n_D1_A));    // red
    pull #(.OHMS(10000), .RAIL(1)) R1 (.p1(P3V3), .p2(RST_N));    // 10k
    pull #(.OHMS(1000), .RAIL(1)) R2 (.p1(P3V3), .p2(n_D1_A));    // 1k
    button SW1 (.p1(GND), .p2(RST_N));    // RESET
    ic_APX803S_29SA U1 (.p1(GND), .p2(RST_N), .p3(P3V3));
endmodule
