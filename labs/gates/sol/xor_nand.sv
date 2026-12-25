// 用四个与非门搭异或
module xor_nand (
    input  logic a,
    input  logic b,
    output wire  y
);
    wire m, p, q;

    nand g1 (m, a, b);     // m = ~(a & b)：只有 a、b 都是 1 时为 0
    nand g2 (p, a, m);     // p = 0 当且仅当 a = 1 而 m = 1，也就是 a = 1、b = 0
    nand g3 (q, b, m);     // q = 0 当且仅当 b = 1、a = 0
    nand g4 (y, p, q);     // p、q 有一个是 0，y 就是 1
endmodule
