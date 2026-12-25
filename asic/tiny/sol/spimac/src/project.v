/*
 * SPDX-License-Identifier: Apache-2.0
 * SPI 从机里的小加速器：主机送来一串有符号字节，它在里面做乘加，算完再读走。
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

    wire miso, miso_oe;
    wire signed [23:0] acc;

    spimac u_spimac (
        .clk(clk), .rst(!rst_n),
        .cs_n(uio_in[0]), .mosi(uio_in[1]), .sck(uio_in[3]),
        .miso(miso), .miso_oe(miso_oe), .acc(acc)
    );

    assign uo_out  = acc[7:0];
    assign uio_out = {5'd0, miso, 2'd0};
    assign uio_oe  = {5'd0, miso_oe, 2'd0};

    wire _unused = &{ena, ui_in, uio_in[2], uio_in[7:4], acc[23:8], 1'b0};

endmodule
