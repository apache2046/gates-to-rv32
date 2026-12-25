// 译码器：编号变成独热。en 为 0 时一位都不亮
module decoder #(
    parameter  int N  = 8,
    localparam int IW = $clog2(N)               // 由别的参数算出来，外面改不了
) (
    input  logic          en,
    input  logic [IW-1:0] idx,
    output logic [N-1:0]  hot
);
    assign hot = N'(en) << idx;                 // 先把 en 放在第 0 位，再左移 idx 位
endmodule
