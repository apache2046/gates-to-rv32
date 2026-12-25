// 与非门版的 SR 锁存器。两个输入都是 0 的时候起作用：sn = 0 置位，rn = 0 复位，都是 1 时保持
`timescale 1ns/1ps
module sr_nand (
    input  logic sn,
    input  logic rn,
    output wire  q,
    output wire  qn
);
    // 你来改：现在没有一根线绕回来，松开之后就忘了
    nand #1 g1 (q,  sn, sn);
    nand #1 g2 (qn, rn, rn);
endmodule
