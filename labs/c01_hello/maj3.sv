// 练习 1.1：三人表决器。a、b、c 中至少两个为 1 时，y 为 1。
// 把下面这行 assign 换成你的实现，然后运行 make sim-maj3
module maj3 (
    input  logic a,
    input  logic b,
    input  logic c,
    output logic y
);
    assign y = 1'b0;    // TODO：换成正确的表达式
endmodule
