// 一个与门，用老式的 always @(…) 写，敏感信号由人来列
module sens (
    input  logic a,
    input  logic b,
    output logic y
);
    always @(a) y = a & b;          // 漏了 b
endmodule
