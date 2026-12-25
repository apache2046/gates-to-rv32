// D 锁存器：en 为 1 时透明（q 跟着 d 走），en 为 0 时保持。
// D 是每个门的延迟，单位 ns，不写就是 1
`timescale 1ns/1ps
module d_latch #(parameter D = 1) (
    input  logic d,
    input  logic en,
    output wire  q,
    output wire  qn
);
    wire dn, sn, rn;

    not  #D g0 (dn, d);
    nand #D g1 (sn, d,  en);       // en = 1 且 d = 1：sn 变 0，把 q 置成 1
    nand #D g2 (rn, dn, en);       // en = 1 且 d = 0：rn 变 0，把 q 清成 0
    nand #D g3 (q,  sn, qn);       // 这两个交叉连接的与非门负责记住
    nand #D g4 (qn, rn, q);
endmodule
