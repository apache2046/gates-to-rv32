// 七段数码管的 b 段，用卡诺图化简；10 – 15 是无关项
module segb (
    input  logic d3,       // 化简之后用不着它了
    input  logic d2,
    input  logic d1,
    input  logic d0,
    output logic y
);
    // 三个圈：第一行和最后一行（~d2），第一列（~d1 & ~d0），第三列（d1 & d0）
    assign y = ~d2 | (~d1 & ~d0) | (d1 & d0);
endmodule
