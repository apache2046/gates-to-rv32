// 乘法，纯组合逻辑。
module mul #(
    parameter int W = 16
) (
    input  logic [W-1:0]   a,
    input  logic [W-1:0]   b,
    output logic [2*W-1:0] y
);
    assign y = a * b;
endmodule
