/*
 * SPDX-License-Identifier: Apache-2.0
 * 音乐盒：ui_in[0] = 1 时从 uio_out[7] 放《小星星》，uo_out[0] 上的灯一直在呼吸。
 */

`default_nettype none

/* verilator lint_off DECLFILENAME */   // 文件名 project.v 是模板定的，和模块名对不上，这一条不用管
module tt_um_yourname_music (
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

    wire audio, led;

    // 引脚的变化和时钟没有关系，先过两级触发器
    reg [1:0] play;
    always @(posedge clk) play <= {play[0], ui_in[0]};

    music  u_music  (.clk(clk), .rst(!rst_n), .play(play[1]), .audio(audio));
    breath u_breath (.clk(clk), .rst(!rst_n), .led(led));

    assign uo_out  = {7'd0, led};
    assign uio_out = {audio, 7'd0};
    assign uio_oe  = 8'b1000_0000;               // 只有第 7 个双向引脚是输出

    wire _unused = &{ena, ui_in[7:1], uio_in, 1'b0};

endmodule
