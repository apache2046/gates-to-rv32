// 三人表决：至少两个为 1 时，y 为 1
module maj3 (
    input  logic a,
    input  logic b,
    input  logic c,
    output logic y
);
    assign y = (~a &  b &  c)
             | ( a & ~b &  c)
             | ( a &  b & ~c);
endmodule
