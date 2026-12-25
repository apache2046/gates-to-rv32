// 练习 mux2_gates：还是二选一，但只许用 &、|、~ 三种运算符
module mux2_gates (
    input  logic a,
    input  logic b,
    input  logic sel,
    output logic y
);
    assign y = a & b;    // 换成正确的表达式
endmodule
