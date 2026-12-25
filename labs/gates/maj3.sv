// 三人表决：至少两个为 1 时，y 为 1。照着真值表里 y = 1 的四行抄下来的“与或式”
module maj3 (
    input  logic a,
    input  logic b,
    input  logic c,
    output logic y
);
    assign y = (~a &  b &  c)      // a b c = 0 1 1 的那一行
             | ( a & ~b &  c)      // 1 0 1
             | ( a &  b & ~c)      // 1 1 0
             | ( a &  b &  c);     // 1 1 1
endmodule
