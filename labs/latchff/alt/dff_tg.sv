// 主从 D 触发器的另一种搭法：四个传输门，加几个反相器，用晶体管写出来。
// 接口和 dff_ms 一样，所以能用同一个测试台量。
// clkn 比 clk 晚一个门，那一小段时间里新值和旧值会同时抢一个存储点。
// 所以负责维持的两个反相器做得弱一些（weak），抢不过送新值进来的那一路
`timescale 1ns/1ps
module dff_ms #(parameter D = 1) (
    input  logic d,
    input  logic clk,
    output wire  q,
    output wire  qn
);
    wire clkn;
    wire a, an, ab;         // 主锁存器：a 是存储点，an 是它的反，ab 再反一次，用来自己维持自己
    wire b, bb;             // 从锁存器：b 是存储点

    not #D c0 (clkn, clk);

    nmos t1n (a, d, clkn);          // 传输门 1：clk = 0 时把 d 放进来
    pmos t1p (a, d, clk);
    not #D i1 (an, a);
    not (weak0, weak1) #D i2 (ab, an);
    nmos t2n (a, ab, clk);          // 传输门 2：clk = 1 时把环接上，自己维持
    pmos t2p (a, ab, clkn);

    nmos t3n (b, an, clk);          // 传输门 3：clk = 1 时把存好的值送出去
    pmos t3p (b, an, clkn);
    not #D i3 (q,  b);
    not (weak0, weak1) #D i4 (bb, q);
    nmos t4n (b, bb, clkn);         // 传输门 4：clk = 0 时把环接上
    pmos t4p (b, bb, clk);

    not #D i5 (qn, q);
endmodule
