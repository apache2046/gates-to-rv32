// 除法器，最短的写法：交给综合器。a ÷ b 的商 q 和余数 r，都是无符号数
module div #(
    parameter int N = 8
) (
    input  logic [N-1:0] a, b,
    output logic [N-1:0] q, r
);
    assign q = a / b;               // b 是 0 的时候，仿真器给出 x
    assign r = a % b;
endmodule
