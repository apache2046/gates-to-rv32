// 三人表决：换个想法。c 投了赞成票，另外两个人有一个赞成就够；c 反对，那两个人必须都赞成
module maj3 (
    input  logic a,
    input  logic b,
    input  logic c,
    output logic y
);
    assign y = c ? (a | b) : (a & b);
endmodule
