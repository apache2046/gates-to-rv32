// 切片、拼接、复制
`timescale 1ns/1ps
module nibbles (
    input  logic [7:0]  d,
    output logic [3:0]  hi,
    output logic [7:0]  swapped,
    output logic [15:0] twice,
    output logic        msb
);
    assign hi      = d[7:4];
    assign swapped = {d[7:4], d[3:0]};
    assign twice   = {2{d}};
    assign msb     = d[7];
endmodule
