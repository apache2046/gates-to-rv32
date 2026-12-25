// 下降沿触发、带异步清零的主从触发器：
//   clk 从 1 变 0 时，q 换成 d；别的时候 q 不动
//   clr = 1 时，不管 clk 是什么，q 立刻变成 0；松开之后保持 0，直到下一个下降沿
`timescale 1ns/1ps

// D 锁存器，多了一根 clr：为 1 时把 q 压成 0
module latch_clr (
    input  logic d,
    input  logic en,
    input  logic clr,
    output wire  q,
    output wire  qn
);
    wire dn, sn, rn, clrn;

    not  #1 g0 (dn, d);
    not  #1 g5 (clrn, clr);
    nand #1 g1 (sn, d,  en, clrn);          // clr = 1 时 sn 一定是 1，门开着也不许置位
    nand #1 g2 (rn, dn, en);
    nand #1 g3 (q,  sn, qn);
    nand #1 g4 (qn, rn, q, clrn);           // clr = 1 时 qn 一定是 1，于是 q = 0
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

    latch_clr master (.d(d), .en(clk),  .clr(clr), .q(m), .qn());     // clk = 1 时开，下降沿关门
    latch_clr slave  (.d(m), .en(clkn), .clr(clr), .q(q), .qn(qn));   // clk = 0 时开；两个都要清
endmodule
