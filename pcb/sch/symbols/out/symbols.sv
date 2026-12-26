// 由 KiCad 的网表自动生成（lib/net2sv.py），不要手改：symbols.net，11 个器件，29 个网络。
`timescale 1ns / 1ps

module symbols (
    J1_1,               // Pin_1
    J1_2,               // Pin_2
    J1_3                // Pin_3
);
    inout wire J1_1, J1_2, J1_3;
    wire n_U5_GND_Pad3;

    coupling C1 (.p1(), .p2());    // 100n
    led D1 (.p1(), .p2());    // green
    resistor #(.OHMS(0)) F1 (.p1(), .p2());    // 0.75A
    resistor #(.OHMS(0)) FB1 (.p1(), .p2());    // 120R
    ic_BSS138 Q1 (.p1(), .p2(), .p3());
    resistor #(.OHMS(10000)) R1 (.p1(), .p2());    // 10k
    button SW1 (.p1(), .p2());    // RESET
    ic_TLV75533 U5 (.p1(), .p2(), .p3(n_U5_GND_Pad3), .p4(), .p5(), .p6(), .p7(n_U5_GND_Pad3));
    ic__ U9 (.p1(), .p2(), .p3());
    ic_12MHz Y1 (.p1(), .p2());
endmodule
