/*
 * SPDX-License-Identifier: Apache-2.0
 * Tiny Tapeout 的外壳：端口的名字和位数都是规定好的，一个也不能少。里面是我们自己的计数器。
 */

`default_nettype none

/* verilator lint_off DECLFILENAME */   // 文件名 project.v 是模板定的，和模块名对不上，这一条不用管
module tt_um_yourname_counter8 (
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

    counter u_counter (
        .clk(clk),
        .rst(!rst_n),           // 我们的计数器用高有效的复位
        .en (ui_in[0]),
        .q  (uo_out)
    );

    // 不用的输出一律接 0；不用的输入收在一起，免得工具提示
    assign uio_out = 8'd0;
    assign uio_oe  = 8'd0;
    wire _unused = &{ena, ui_in[7:1], uio_in, 1'b0};

endmodule
