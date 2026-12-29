// 32 位相等比较
module eq32 (
    input  logic [31:0] a, b,
    output logic        eq
);
    assign eq = (a == b);
endmodule
