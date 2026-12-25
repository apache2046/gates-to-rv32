// 16 位除法，一个周期里做完。
module div (
    input  logic [15:0] a,
    input  logic [15:0] b,
    output logic [15:0] q
);
    assign q = a / b;
endmodule
