// 切片、拼接、复制：全部只是“重新排线”，不需要任何逻辑门
module nibbles (
    input  logic [7:0]  d,
    output logic [7:0]  swapped,    // 高低 4 位对调
    output logic [7:0]  reversed,   // 8 位顺序颠倒
    output logic [15:0] twice,      // 把 d 抄两遍
    output logic        msb         // 最高位
);
    assign swapped  = {d[3:0], d[7:4]};
    assign reversed = {d[0], d[1], d[2], d[3], d[4], d[5], d[6], d[7]};
    assign twice    = {2{d}};
    assign msb      = d[7];
endmodule
