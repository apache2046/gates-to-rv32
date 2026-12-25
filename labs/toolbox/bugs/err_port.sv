// 二选一：sel 为 0 时输出 a，为 1 时输出 b
module mux2 (
    input  logic a,
    input  logic b,
    input  logic sel,
    output logic out
);
    assign out = sel ? b : a;
endmodule
