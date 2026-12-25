// 移位寄存器：每拍移一位。serial 逐位进来，para 是最近 N 位，并排送出（串行转并行）
module shiftreg #(
    parameter int N = 8
) (
    input  logic         clk,
    input  logic         en,
    input  logic         serial,
    output logic [N-1:0] para
);
    always_ff @(posedge clk)
        if (en) para <= N'({para, serial});     // 拼成 N+1 位再截掉最高位；右边读到的都是旧值
endmodule
