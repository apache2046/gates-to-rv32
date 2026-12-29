// 32 位的二选一，输出取反
module busmux (
    input  logic [31:0] a, b,
    input  logic        s,
    output logic [31:0] y
);
    assign y = ~(s ? b : a);
endmodule
