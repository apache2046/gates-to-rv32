/*
 * SPDX-License-Identifier: Apache-2.0
 * SPI 从机里的小加速器：主机送来一串有符号字节，它在里面做乘加，算完再读走。
 * 现在是一个空壳：引脚接好了，什么也不做。
 */

`default_nettype none

/* verilator lint_off DECLFILENAME */   // 文件名 project.v 是模板定的，和模块名对不上，这一条不用管
module tt_um_yourname_spimac (
    input  wire [7:0] ui_in,    // 专用输入
    output wire [7:0] uo_out,   // 专用输出
    input  wire [7:0] uio_in,   // 双向引脚：输入
    output wire [7:0] uio_out,  // 双向引脚：输出
    output wire [7:0] uio_oe,   // 双向引脚：方向，1 是输出
    input  wire       ena,      // 这一格被选中时为 1，可以不管
    input  wire       clk,      // 时钟
    input  wire       rst_n     // 复位，低有效
);
/* verilator lint_on DECLFILENAME */

    wire cs_n = uio_in[0];
    wire mosi = uio_in[1];
    wire sck  = uio_in[3];

    // 从这里开始。SCK 不要当时钟用：把它当成普通的输入，在 clk 下采样，自己认出上升沿和下降沿。
    wire        miso    = 1'b0;
    wire        miso_oe = 1'b0;
    wire [23:0] acc     = 24'd0;

    assign uo_out  = acc[7:0];
    assign uio_out = {5'd0, miso, 2'd0};
    assign uio_oe  = {5'd0, miso_oe, 2'd0};

    wire _unused = &{ena, clk, rst_n, ui_in, uio_in, cs_n, mosi, sck, acc[23:8], 1'b0};

endmodule
