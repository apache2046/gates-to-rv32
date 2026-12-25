// 芯片内部，两个数据源轮流用一根线：用选择器。任何时候都恰好有一个人在驱动 y
`timescale 1ns/1ps
module share (
    input  logic a,
    input  logic b,
    input  logic sel,           // 0：轮到 a；1：轮到 b
    output logic y
);
    assign y = sel ? b : a;
endmodule
