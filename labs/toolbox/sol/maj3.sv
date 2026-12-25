// 三人表决。a、b、c 里至少两个为 1 时，y 为 1
module maj3 (
    input  logic a,
    input  logic b,
    input  logic c,
    output logic y
);
    assign y = (a & b) | (a & c) | (b & c);    // 任意两个同时为 1 就够了
endmodule
