// 芯片内部，两个数据源轮流用一根线：用三态门的写法
`timescale 1ns/1ps
module share (
    input  logic a,
    input  logic b,
    input  logic sel,           // 0：轮到 a；1：轮到 b
    output logic y
);
    wire line;
    assign line = !sel ? a : 1'bz;
    assign line =  sel ? b : 1'bz;
    assign y    = line;
endmodule
