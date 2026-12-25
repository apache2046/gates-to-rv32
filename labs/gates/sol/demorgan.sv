// 用德摩根律把取反推到输入上
module demorgan (
    input  logic a,
    input  logic b,
    input  logic c,
    output logic y1,
    output logic y2,
    output logic y3
);
    assign y1 = ~a | ~b | ~c;           // 三个的“与”取反：每个取反，与变成或
    assign y2 = ~a & b;                 // 或变成与；~b 再取反，就是 b
    assign y3 = (~a | ~b) & ~c;         // 先拆外层的或，再拆里面的与
endmodule
