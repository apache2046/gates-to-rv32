// 只比三次，六种次序查表。
module med3 (
    input  logic [7:0] a, b, c,
    output logic [7:0] m
);
    logic ab, bc, ac;
    assign ab = a > b;
    assign bc = b > c;
    assign ac = a > c;
    assign m  = ab == bc ? b : ab == ac ? c : a;
endmodule
