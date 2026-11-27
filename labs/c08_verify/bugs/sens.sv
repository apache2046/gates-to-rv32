// 仿真和电路不一致的例子之一：敏感列表里漏了一个信号（老式的 always @(…) 写法才会出这种事）。
module sens (
    input  logic a,
    input  logic b,
    output logic y
);
    always @(a) y = a & b;          // 只有 a 变化时仿真器才重算；b 变了，y 不跟着变
endmodule
