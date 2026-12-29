// 32 位无符号小于
module lt32 (
    input  logic [31:0] a, b,
    output logic        lt
);
    assign lt = (a < b);
endmodule
