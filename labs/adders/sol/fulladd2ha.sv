// 参考答案：两个半加器加一个或门
module fulladd2ha (
    input  logic a, b, cin,
    output logic sum, cout
);
    logic s1, c1, c2;
    halfadd h1 (.a(a),  .b(b),   .s(s1),  .c(c1));
    halfadd h2 (.a(s1), .b(cin), .s(sum), .c(c2));
    assign cout = c1 | c2;                  // 两个进位不会同时为 1：c1 为 1 时 s1 是 0，c2 就是 0
endmodule
