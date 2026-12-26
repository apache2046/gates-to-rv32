// 仿真网表时，用这几个触发器顶替工艺库里的同名模块。两处不同：
//   · 时钟沿过后 0.3 ns 才出结果。库里的模型不要时间，而时钟树各个分支的缓冲器有多有少，在仿真里先后差了几小步，
//     跑得快的那只就会把新值塞给还没有动的那只。真的触发器从时钟到输出本来就要零点几纳秒。
//   · 上电时是 0 还是 1，随机。真的也是这样。库里的模型给 x，x 进了没有复位的寄存器，就在加法器、选择器里越传越多，再也出不来。
// 最后那半句：复位看的是电平，从通电起就按着的也算；而 always 只等得到沿。
// SRAM 宏的模型也照这个意思改两处，见 chip.py 的 silicon()。
`timescale 1ns/1ps
`define FLOP reg q = $random; assign #0.3 Q = q; always @(posedge CLK or negedge RESET_B) if (!RESET_B) q <= 1'b0; else q <= D; initial #0.1 if (RESET_B === 1'b0) q = 1'b0;
module sg13g2_dfrbpq_1 (output wire Q, input wire CLK, D, RESET_B);
    `FLOP
endmodule
module sg13g2_dfrbpq_2 (output wire Q, input wire CLK, D, RESET_B);
    `FLOP
endmodule
module sg13g2_dfrbp_1 (output wire Q, Q_N, input wire CLK, D, RESET_B);
    `FLOP
    assign #0.3 Q_N = !q;
endmodule
module sg13g2_dfrbp_2 (output wire Q, Q_N, input wire CLK, D, RESET_B);
    `FLOP
    assign #0.3 Q_N = !q;
endmodule
