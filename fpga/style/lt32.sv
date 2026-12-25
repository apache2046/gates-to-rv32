// 大小比较：背后是一次减法。
module lt32 (
    input  logic [31:0] a,
    input  logic [31:0] b,
    output logic        y
);
    assign y = (a < b);
endmodule
