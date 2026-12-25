// 两个 8 位数里大的那个
module max2 (
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    assign y = (a > b) ? a : b;
endmodule
