// 电源这一路的器件，加上 USB 的保护和晶体。每只引脚一个端口，编号照数据手册。
// 电压在数字仿真里只有“有”和“没有”。要紧的是次序和时间：谁先有电，谁等谁。输入没有接好，输出就没有电。
// 其余的芯片（FPGA、flash、USB 桥……）的模型在 computer/sim/parts/。
`timescale 1ns / 1ps

// U6：TLV75712PDBV，5 V 变 1.2 V，SOT-23-5。数据手册：从 EN 变高到输出稳定，典型 550 µs
module tlv75712 #(
    parameter realtime START = 550_000.0
) (
    input  wire p1_in,
    input  wire p2_gnd,
    input  wire p3_en,
    inout  wire p4_nc,
    output wire p5_out
);
    logic good = 1'b0;
    wire  on   = (p1_in === 1'b1) && (p2_gnd === 1'b0) && (p3_en === 1'b1);
    always @(on) good = 1'b0;                          // 断电马上没有，来电要等一等
    always @(on or good) if (on && !good) begin
        #(START) if (on) good = 1'b1;
    end
    assign p5_out = good ? 1'b1 : 1'bz;
endmodule

// U5：TLV75533PDRV，5 V 变 3.3 V，WSON-6，底下有散热焊盘（7 号）。脚的次序和上面那只不一样
module tlv75533 (
    output wire p1_out,
    inout  wire p2_nc,
    input  wire p3_gnd,
    input  wire p4_en,
    inout  wire p5_nc,
    input  wire p6_in,
    input  wire p7_pad
);
    tlv75712 same (.p1_in(p6_in), .p2_gnd(p3_gnd | p7_pad), .p3_en(p4_en), .p4_nc(p2_nc),
                   .p5_out(p1_out));
endmodule

// U8：TPS22917 负载开关，SOT-23-6。ON 高过 1.0 V 就接通，所以 1.2 V 能当它的命令。
// CT 脚上 1 nF：每毫秒升 1.9 V，升到 3.3 V 要 1.7 ms。中途的电压数字仿真看不到，只算时间
module tps22917 #(
    parameter realtime RISE = 1_700_000.0
) (
    input  wire p1_vin,
    input  wire p2_gnd,
    input  wire p3_on,
    inout  wire p4_ct,
    inout  wire p5_qod,
    output wire p6_vout
);
    tlv75712 #(.START(RISE)) same (.p1_in(p1_vin), .p2_gnd(p2_gnd), .p3_en(p3_on), .p4_nc(p5_qod),
                                   .p5_out(p6_vout));
endmodule

// U10：USBLC6-2SC6，保护两根数据线。1 和 6、3 和 4 在里面各是一根线；要接好电源和地，才挡得住静电
module usblc6 (
    inout wire p1_io1,
    input wire p2_gnd,
    inout wire p3_io2,
    inout wire p4_io2,
    input wire p5_vbus,
    inout wire p6_io1
);
    tran a (p1_io1, p6_io1);
    tran b (p3_io2, p4_io2);
endmodule

// Y2：12 MHz 晶体。自己不会动，要靠 USB 桥里的放大器推；桥的模型不看时钟，这里只占住位置
module crystal (
    inout wire p1,
    input wire p2_gnd,
    inout wire p3,
    input wire p4_gnd
);
endmodule
