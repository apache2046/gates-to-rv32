// 16 × 16 无符号乘法器。怎样搭由综合工具决定
module mul16 (
    input  logic [15:0] a, b,
    output logic [31:0] p
);
    assign p = a * b;
endmodule
