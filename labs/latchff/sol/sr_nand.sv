// 与非门版的 SR 锁存器。两个输入都是 0 的时候起作用：sn = 0 置位，rn = 0 复位，都是 1 时保持
`timescale 1ns/1ps
module sr_nand (
    input  logic sn,
    input  logic rn,
    output wire  q,
    output wire  qn
);
    nand #1 g1 (q,  sn, qn);        // sn = 0 时 q 一定是 1
    nand #1 g2 (qn, rn, q);         // rn = 0 时 qn 一定是 1，于是 q 变 0
endmodule
