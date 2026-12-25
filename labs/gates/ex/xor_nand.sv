// 练习 xor_nand：只用 nand 搭出异或门。y = a ^ b
// nand 的写法：nand 名字 (输出, 输入, 输入);  中间的连线用 wire 声明
module xor_nand (
    input  logic a,
    input  logic b,
    output wire  y
);
    wire m;

    nand g1 (m, a, b);
    nand g2 (y, m, m);     // 从这里开始改，再添上需要的门
endmodule
