// D 锁存器：en 为 1 时“透明”（q 跟着 d 走），en 为 0 时保持。
// 前两个与非门把 d 变成一对“置位 / 复位”信号，后两个与非门就是一个 SR 锁存器。
`timescale 1ns/1ps
module d_latch (
    input  logic d,
    input  logic en,
    output wire  q,
    output wire  qn
);
    wire dn, sn, rn;

    not  #1 g0 (dn, d);
    nand #1 g1 (sn, d,  en);        // en = 1 且 d = 1：sn 拉低，把 q 置 1
    nand #1 g2 (rn, dn, en);        // en = 1 且 d = 0：rn 拉低，把 q 清 0
    nand #1 g3 (q,  sn, qn);        // 这两个交叉连接的与非门负责“记住”
    nand #1 g4 (qn, rn, q);
endmodule
