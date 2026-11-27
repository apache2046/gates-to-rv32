// 练习 0.1 的参考答案：与非门版的 SR 锁存器，输入低有效。
`timescale 1ns/1ps
module sr_nand (
    input  logic sn,        // 置位，低有效
    input  logic rn,        // 复位，低有效
    output wire  q,
    output wire  qn
);
    nand #1 g1 (q,  sn, qn);        // sn = 0：q 被强制成 1
    nand #1 g2 (qn, rn, q);         // rn = 0：qn 被强制成 1，于是 q 变 0
endmodule
