// 下降沿触发、带异步清零的主从触发器：
//   clk 从 1 变 0 时，q 换成 d；别的时候 q 不动
//   clr = 1 时，不管 clk 是什么，q 立刻变成 0；松开之后保持 0，直到下一个下降沿
`timescale 1ns/1ps

// D 锁存器，和正文里的一样，多了一根还没有用上的 clr
module latch_clr (
    input  logic d,
    input  logic en,
    input  logic clr,
    output wire  q,
    output wire  qn
);
    wire dn, sn, rn, clrn;

    not  #1 g0 (dn, d);
    not  #1 g5 (clrn, clr);                 // 你来用上它
    nand #1 g1 (sn, d,  en);
    nand #1 g2 (rn, dn, en);
    nand #1 g3 (q,  sn, qn);
    nand #1 g4 (qn, rn, q);
endmodule

module dffn_clr (
    input  logic d,
    input  logic clk,
    input  logic clr,
    output wire  q,
    output wire  qn
);
    wire clkn, m;

    not #1 g (clkn, clk);

    // 你来改：现在是上升沿触发
    latch_clr master (.d(d), .en(clkn), .clr(clr), .q(m), .qn());
    latch_clr slave  (.d(m), .en(clk),  .clr(clr), .q(q), .qn(qn));
endmodule
