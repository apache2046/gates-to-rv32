// 组合乘法器：两个 N 位无符号数相乘，积是 2N 位。
// 积比乘数宽一倍，所以 a * b 会按 2N 位来算（第 2 章的位宽规则），高位不会丢。
module mul #(
    parameter int N = 8
) (
    input  logic [N-1:0]   a,
    input  logic [N-1:0]   b,
    output logic [2*N-1:0] p
);
    assign p = a * b;
endmodule
