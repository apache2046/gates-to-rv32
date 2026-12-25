// 三人表决：至少两个输入是 1，y 就是 1。写成五个门，给练习 pick 用
module maj3 (
    input  logic a,
    input  logic b,
    input  logic c,
    output logic y
);
    logic p, q, r, s;

    assign p = a & b;
    assign q = b & c;
    assign r = a & c;
    assign s = p | q;
    assign y = s | r;
endmodule
