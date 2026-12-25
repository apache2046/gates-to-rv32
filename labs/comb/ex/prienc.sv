// 练习 prienc：任意宽度的优先编码器，编号大的优先
//   valid：req 里至少有一位是 1；idx：最高的那个 1 的编号，valid 为 0 时 idx 为 0
// 要求 N = 1、5、8、32 都对。现在这份只在 N = 8 时能用
module prienc #(
    parameter  int N = 8,
    localparam int W = 3            // 编号要几位？由 N 算出来，注意 N = 1
) (
    input  logic [N-1:0] req,
    output logic [W-1:0] idx,
    output logic         valid
);
    always_comb begin
        idx   = '0;
        valid = |req;
        for (int i = 0; i < 8; i++)
            if (req[i]) idx = W'(i);
    end
endmodule
