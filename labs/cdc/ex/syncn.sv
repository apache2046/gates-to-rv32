// 练习 ★：级数可以选的同步器。STAGES = 2 时和 sync2 一样，STAGES = 3 时多一级，依此类推（不会小于 2）。
// 要求：第一级直接接 d；每一级的输出只接到下一级；q 就是最后一级。
module syncn #(
    parameter int STAGES = 2
) (
    input  logic clk,
    input  logic d,
    output logic q
);
    // TODO：把下面这一句换成 STAGES 只触发器串成的一条链
    assign q = d;

    logic unused;
    assign unused = clk;
endmodule
