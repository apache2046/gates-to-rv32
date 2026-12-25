// 故意写错的一份，用来检验测试台
module oh2bin #(
    parameter  int N  = 8,
    localparam int IW = $clog2(N)
) (
    input  logic [N-1:0]  hot,
    output logic [IW-1:0] idx                   // 一个 1 也没有时是 0，要另外看 hot 是不是全 0
);
    always_comb begin
        idx = '0;
        for (int i = 0; i < N - 1; i++)
            if (hot[i]) idx = idx | IW'(i);
    end
endmodule
