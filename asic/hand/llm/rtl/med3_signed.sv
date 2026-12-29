// 看错了题：把字节当成有符号数。（考裁判用的，故意错。）
module med3 (
    input  logic [7:0] a, b, c,
    output logic [7:0] m
);
    logic ab, bc, ac;
    assign ab = $signed(a) > $signed(b);
    assign bc = $signed(b) > $signed(c);
    assign ac = $signed(a) > $signed(c);
    assign m  = ab == bc ? b : ab == ac ? c : a;
endmodule
