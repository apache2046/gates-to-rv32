// 练习 demorgan：用德摩根律改写三个式子，把取反一直推到输入上。
// 改完之后，每个 ~ 后面都直接跟着一个信号名，不再出现“~(”
module demorgan (
    input  logic a,
    input  logic b,
    input  logic c,
    output logic y1,
    output logic y2,
    output logic y3
);
    assign y1 = ~(a & b & c);
    assign y2 = ~(a | ~b);
    assign y3 = ~((a & b) | c);
endmodule
