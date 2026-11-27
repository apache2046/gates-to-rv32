// SR 锁存器：两个或非门，各自的输出接到对方的输入上。
// 这是“门级”的写法：nor 是语言自带的门，#1 表示这个门有 1 ns 的延迟。
// 后面的章节不会这样写电路；这里是为了看清楚“记忆”是怎么从两个门里长出来的。
`timescale 1ns/1ps
module sr_latch (
    input  logic s,         // set：置 1
    input  logic r,         // reset：清 0
    output wire  q,
    output wire  qn         // q 的反相
);
    nor #1 g1 (q,  r, qn);
    nor #1 g2 (qn, s, q);
endmodule
