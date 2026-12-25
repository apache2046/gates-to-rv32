// 两张查找表、一只触发器。跟着它们走一遍：代码 → 网表 → 位流 → 从位流读回来。
module lut_demo (
    input  logic clk,
    input  logic a,
    input  logic b,
    input  logic c,
    input  logic d,
    output logic y,
    output logic q
);
    assign y = (a & b) | (c ^ d);
    always_ff @(posedge clk) q <= a & ~q;
endmodule
