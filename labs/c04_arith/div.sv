// 组合除法器：a ÷ b，给出商 q 和余数 r（都是无符号数）。
// 除数为 0 时仿真给出 x；真实电路会给出某个确定的值，是多少由电路结构决定，不要依赖它。
module div #(
    parameter int N = 8
) (
    input  logic [N-1:0] a,
    input  logic [N-1:0] b,
    output logic [N-1:0] q,
    output logic [N-1:0] r
);
    assign q = a / b;
    assign r = a % b;
endmodule
