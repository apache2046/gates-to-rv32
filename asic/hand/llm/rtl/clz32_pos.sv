// 先找最高的 1 在第几位：每次对半选，位置的五位就出来了；31 减去它，正好是逐位取反。（审稿时提的。）
module clz32 (
    input  logic [31:0] x,
    output logic [5:0]  n
);
    logic [15:0] h;
    logic [7:0]  q;
    logic [3:0]  e;
    logic [1:0]  p;
    logic s4, s3, s2, s1, zero;
    assign s4   = |x[31:16];
    assign h    = s4 ? x[31:16] : x[15:0];
    assign s3   = |h[15:8];
    assign q    = s3 ? h[15:8] : h[7:0];
    assign s2   = |q[7:4];
    assign e    = s2 ? q[7:4] : q[3:0];
    assign s1   = |e[3:2];
    assign p    = s1 ? e[3:2] : e[1:0];
    assign zero = ~|p;                      // 一路选下来都没有 1，就是全 0
    assign n    = {zero, ~{s4, s3, s2, s1, p[1]} & {5{~zero}}};
endmodule
