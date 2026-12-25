// 二进制与格雷码互转。格雷码加 1 只变一位，计数值要过时钟域就先换成它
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
        for (int k = 0; k < $clog2(W); k++)     // 每一位要异或它上面的全部位，按 1、2、4 的跨度合并
            back = back ^ (back >> (1 << k));
    end
endmodule
