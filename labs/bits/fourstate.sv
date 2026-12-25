// 同一组输入，送进四种运算和一个三态输出，看 x 和 z 怎样传下去
`timescale 1ns/1ps
module fourstate (
    input  logic a,
    input  logic b,
    input  logic s,
    input  logic en,
    output logic y_and,
    output logic y_or,
    output logic y_xor,
    output logic y_mux,
    output wire  y_tri
);
    assign y_and = a & b;
    assign y_or  = a | b;
    assign y_xor = a ^ b;
    assign y_mux = s ? a : b;
    assign y_tri = en ? a : 1'bz;       // en 为 0 时松手：这根线没有人驱动
endmodule
