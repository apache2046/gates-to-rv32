// 练习 1.1 参考答案：任意两个输入同时为 1，输出就是 1。
module maj3 (
    input  logic a,
    input  logic b,
    input  logic c,
    output logic y
);
    assign y = (a & b) | (a & c) | (b & c);
endmodule
