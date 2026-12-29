// 8 × 8 位无符号乘法
module mul8 (
    input  logic [7:0]  a, b,
    output logic [15:0] p
);
    assign p = a * b;
endmodule
