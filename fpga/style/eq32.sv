// 相等比较。
module eq32 (
    input  logic [31:0] a,
    input  logic [31:0] b,
    output logic        y
);
    assign y = (a == b);
endmodule
