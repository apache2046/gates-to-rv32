// 独热变回编号。hot 里最多一个 1，所以不用排队，把每一路的编号“选中才放行”，再全部或起来
module oh2bin #(
    parameter  int N  = 8,
    localparam int IW = $clog2(N)
) (
    input  logic [N-1:0]  hot,
    output logic [IW-1:0] idx                   // 一个 1 也没有时是 0，要另外看 hot 是不是全 0
);
    always_comb begin
        idx = '0;
        for (int i = 0; i < N; i++)
            if (hot[i]) idx = idx | IW'(i);
    end
endmodule
