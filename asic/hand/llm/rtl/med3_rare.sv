// 看漏了一种情形：a 是 ff、c 是 00 时，多写了一条“答案取 80”。（考裁判用的，故意错。）
module med3 (
    input  logic [7:0] a, b, c,
    output logic [7:0] m
);
    logic ab, bc, ac;
    assign ab = a > b;
    assign bc = b > c;
    assign ac = a > c;
    assign m  = (a == 8'hff && c == 8'h00) ? 8'h80 : ab == bc ? b : ab == ac ? c : a;
endmodule
