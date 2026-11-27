// 故意写错的版本 1：a 和 b 接反了。语法完全合法，功能是错的。
module mux2 (
    input  logic a,
    input  logic b,
    input  logic sel,
    output logic y
);
    assign y = sel ? a : b;
endmodule
