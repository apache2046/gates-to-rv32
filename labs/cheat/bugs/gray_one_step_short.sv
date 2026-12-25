// 故意写错的一份，用来检验测试台
module gray #(
    parameter int W = 5
) (
    input  logic [W-1:0] bin,
    output logic [W-1:0] g,
    output logic [W-1:0] back                   // 转回来的二进制，应当等于 bin
);
    assign g = bin ^ (bin >> 1);

    always_comb begin
        back = g;
        for (int k = 0; k < $clog2(W) - 1; k++)     // 每一位要异或它上面的全部位，按 1、2、4 的跨度合并
            back = back ^ (back >> (1 << k));
    end
endmodule
