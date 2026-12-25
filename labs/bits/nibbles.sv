// 切片、拼接、复制：只是把线重新接一遍，一个门也不用
`timescale 1ns/1ps
module nibbles (
    input  logic [7:0]  d,
    output logic [3:0]  hi,             // 高 4 位
    output logic [7:0]  swapped,        // 高低 4 位对调
    output logic [15:0] twice,          // 重复两遍
    output logic        msb             // 最高位
);
    assign hi      = d[7:4];
    assign swapped = {d[3:0], d[7:4]};
    assign twice   = {2{d}};
    assign msb     = d[7];
endmodule
