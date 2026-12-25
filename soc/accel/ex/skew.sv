// 练习 skew：错开进场。
// in 里并排放着 N 个字节，第 g 个是 in[8*g +: 8]，它们属于同一个 k。
// 送进阵列时，第 g 个字节要晚 g 个周期：第 0 个当时就出来，第 1 个晚 1 个周期，第 N−1 个晚 N−1 个周期。
// 每个周期都有新的一组进来，不许丢，不许乱。不需要复位。
module skew #(
    parameter int N = 4
) (
    input  logic           clk,
    input  logic [8*N-1:0] in,
    output logic [8*N-1:0] out
);
    // 现在谁也没有晚
    assign out = in;

    logic unused;
    assign unused = clk;
endmodule
