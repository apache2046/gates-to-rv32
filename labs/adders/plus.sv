// 同样的 N 位加法，直接写 +，结构由综合器决定
module plus #(
    parameter int N = 8
) (
    input  logic [N-1:0] a, b,
    input  logic         cin,
    output logic [N-1:0] sum,
    output logic         cout
);
    // 三个加数都先扩到 N + 1 位，最高位的进位才留得住
    assign {cout, sum} = {1'b0, a} + {1'b0, b} + (N+1)'(cin);
endmodule
