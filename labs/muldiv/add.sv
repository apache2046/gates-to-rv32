// 加法器，用来和乘法、除法比大小
module add #(
    parameter int N = 8
) (
    input  logic [N-1:0] a, b,
    output logic [N-1:0] y
);
    assign y = a + b;
endmodule
