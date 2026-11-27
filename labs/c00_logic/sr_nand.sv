// 练习 0.1：用两个与非门搭一个 SR 锁存器。
// 和或非门的版本相反，这里的输入是“低电平有效”的：sn 为 0 时置 1，rn 为 0 时清 0，两个都是 1 时保持。
// 照 sr_latch.sv 的样子，把两行 nand 补上（每个门的延迟写 #1）。
`timescale 1ns/1ps
module sr_nand (
    input  logic sn,        // 置位，低有效
    input  logic rn,        // 复位，低有效
    output wire  q,
    output wire  qn
);
    // TODO：两个交叉连接的与非门

endmodule
