// 数一数 32 位里有几个 1，写法一：从头加到尾
module popcount (
    input  logic [31:0] d,
    output logic [5:0]  n           // 0 到 32，要 6 位
);
    always_comb begin
        n = 6'd0;
        for (int i = 0; i < 32; i++) n = n + 6'(d[i]);
    end
endmodule
