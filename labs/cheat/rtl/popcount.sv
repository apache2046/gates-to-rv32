// 数一数有几个 1：循环写出来是八个加法器接成一串
module popcount (
    input  logic [7:0] v,
    output logic [3:0] ones                     // 最多 8 个 1，要 4 位才装得下
);
    always_comb begin
        ones = '0;
        for (int k = 0; k < 8; k++)
            ones = ones + {3'b0, v[k]};         // 同一根线反复赋值：后面的用到前面的结果
    end
endmodule
