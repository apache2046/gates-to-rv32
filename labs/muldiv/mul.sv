// 乘法器，最短的写法：交给综合器。两个 N 位无符号数，积是 2N 位
module mul #(
    parameter int N = 8
) (
    input  logic [N-1:0]   a, b,
    output logic [2*N-1:0] p
);
    assign p = a * b;               // 等号左边是 2N 位，所以按 2N 位来乘，高位不会丢
endmodule
