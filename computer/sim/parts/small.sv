// 板子上的几个小零件。每只脚一个端口，编号照数据手册。电阻、电容、普通的灯、按键不在这里，画板子的那一边有。
`timescale 1ns/1ps

// U9：四路三态缓冲器 74LVC125，TSSOP-14。OE# 低，这一路就通；高，输出松手。
module sn74lvc125 (
    input  wire p1_1oe_n, input wire p2_1a, output wire p3_1y,
    input  wire p4_2oe_n, input wire p5_2a, output wire p6_2y, input wire p7_gnd,
    output wire p8_3y,    input wire p9_3a, input  wire p10_3oe_n,
    output wire p11_4y,   input wire p12_4a, input wire p13_4oe_n, input wire p14_vcc
);
    wire power = (p14_vcc === 1'b1) && (p7_gnd === 1'b0);
    assign #4 p3_1y  = (power && p1_1oe_n  === 1'b0) ? p2_1a  : 1'bz;
    assign #4 p6_2y  = (power && p4_2oe_n  === 1'b0) ? p5_2a  : 1'bz;
    assign #4 p8_3y  = (power && p10_3oe_n === 1'b0) ? p9_3a  : 1'bz;
    assign #4 p11_4y = (power && p13_4oe_n === 1'b0) ? p12_4a : 1'bz;
endmodule

// Q1 – Q3：N 沟道场效应管 BSS138，SOT-23：1 门极，2 源极，3 漏极。门极高就通，两个方向都走得过去。
// 作电平转换的时候：门极接 3.3 V，源极那边是芯片（上拉到 3.3 V），漏极那边是键盘（上拉到 5 V）。谁拉低，两边都低；都松手，两边各自
// 被自己的电阻拉到自己的电压。真的管子靠漏极那边先拉低、体二极管先通才打开，结果一样
module bss138 (
    input wire p1_g,
    inout wire p2_s,
    inout wire p3_d
);
    tranif1 channel (p2_s, p3_d, p1_g);
endmodule

// D1：三色灯 XL-5050RGBC。三只灯各有自己的两只脚：4 绿、5 红、6 蓝是正极，3 绿、2 红、1 蓝是负极。
module led_rgb (
    input wire p1_blue_k, input wire p2_red_k, input wire p3_green_k,
    input wire p4_green_a, input wire p5_red_a, input wire p6_blue_a
);
    wire red   = (p5_red_a   === 1'b1) && (p2_red_k   === 1'b0);
    wire green = (p4_green_a === 1'b1) && (p3_green_k === 1'b0);
    wire blue  = (p6_blue_a  === 1'b1) && (p1_blue_k  === 1'b0);
endmodule
