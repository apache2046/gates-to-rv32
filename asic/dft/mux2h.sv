// 二选一，多加了一个与门 w：a 和 b 都是 1 时，不管 sel 怎么切换，y 都不会出现毛刺
module mux2h (
    input  logic a,
    input  logic b,
    input  logic sel,
    output logic y
);
    logic n, t, u, w;

    assign n = ~sel;
    assign t = a & n;
    assign u = b & sel;
    assign w = a & b;          // 真值表里用不着它，它只在 sel 切换的那一瞬间起作用
    assign y = t | u | w;
endmodule
