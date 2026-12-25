// 16 位无符号数除以 10，直接写除号
module div10 (
    input  logic [15:0] x,
    output logic [15:0] q,
    output logic [3:0]  r
);
    assign q = x / 16'd10;
    assign r = 4'(x % 16'd10);
endmodule
