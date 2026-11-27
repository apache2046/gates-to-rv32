// 毛刺：一个二选一，y = s ? a : b。按真值表，a = b = 1 时不管 s 怎么变，y 都应该是 1。
// 可是 s 到 y 有两条路，一条比另一条多过一个反相器；s 变化时两条路不同时到，y 会短暂地掉下去。
`timescale 1ns/1ps
module hazard (
    input  logic a,
    input  logic b,
    input  logic s,
    output wire  y
);
    wire sn, t1, t2;

    not #1 g0 (sn, s);
    and #1 g1 (t1, a, s);           // s = 1 时选 a
    and #1 g2 (t2, b, sn);          // s = 0 时选 b（这条路多一个反相器）
    or  #1 g3 (y,  t1, t2);
endmodule
