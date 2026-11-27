// 三处位宽对不上的写法：仿真器照规则悄悄处理，lint 会逐条指出
module widths_lint (
    input  logic [3:0] a,
    input  logic [7:0] w,
    output logic [3:0] y_trunc,
    output logic [7:0] y_expand,
    output logic       y_cmp
);
    assign y_trunc  = w;            // 8 位塞进 4 位：高 4 位被丢掉
    assign y_expand = a;            // 4 位放进 8 位：高位自动补 0
    assign y_cmp    = (a == w);     // 4 位和 8 位比较：a 先被补成 8 位
endmodule
