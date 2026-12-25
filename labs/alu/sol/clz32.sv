// 数前导零，循环写法：从低位往高位看，后写的覆盖先写的，所以最后留下的是最高的那个 1
module clz32 (
    input  logic [31:0] a,
    output logic [5:0]  n
);
    always_comb begin
        n = 6'd32;                              // 一个 1 都没有
        for (int i = 0; i < 32; i++)
            if (a[i]) n = 6'd31 - i[5:0];
    end
endmodule
