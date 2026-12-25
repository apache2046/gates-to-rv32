/*
 * SPDX-License-Identifier: Apache-2.0
 * Tiny Tapeout 的外壳：端口的名字和位数是规定好的。里面是一块“会弹来弹去的招牌”，画在 VGA 显示器上。
 */

`default_nettype none

/* verilator lint_off DECLFILENAME */   // 文件名 project.v 是模板定的
module tt_um_yourname_bounce (
    input  wire [7:0] ui_in,    // [1:0] 背景图案  [3:2] 速度  [7] 暂停
    output wire [7:0] uo_out,   // 接 Tiny VGA 小板，次序见下面
    input  wire [7:0] uio_in,   // 没有用
    output wire [7:0] uio_out,  // 没有用，接 0
    output wire [7:0] uio_oe,   // 没有用，全部当输入
    input  wire       ena,      // 这一格被选中时为 1，可以不管
    input  wire       clk,      // 25 MHz，一个周期画一个像素
    input  wire       rst_n     // 复位，低有效
);
/* verilator lint_on DECLFILENAME */

    wire       hsync, vsync;
    wire [1:0] r, g, b;

    screen u_screen (
        .clk    (clk),
        .rst    (!rst_n),
        .pattern(ui_in[1:0]),
        .speed  (ui_in[3:2]),
        .pause  (ui_in[7]),
        .hsync  (hsync),
        .vsync  (vsync),
        .r      (r),
        .g      (g),
        .b      (b)
    );

    // 引脚的次序照官方推荐的 Tiny VGA 接法：高位（亮的那一位）在低四脚，低位在高四脚
    assign uo_out = {hsync, b[0], g[0], r[0], vsync, b[1], g[1], r[1]};

    // 不用的输出一律接 0；不用的输入收在一起，免得工具提示
    assign uio_out = 8'd0;
    assign uio_oe  = 8'd0;
    wire _unused = &{ena, ui_in[6:4], uio_in, 1'b0};

endmodule
